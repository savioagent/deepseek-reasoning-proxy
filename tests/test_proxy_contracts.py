"""Hermetic behavioral contracts for DeepSeek reasoning translation.

Tests never open a listening socket or send upstream requests. They exercise
the published proxy's pure transformations and header/boundary logic. The
ClusterMCP CI image must contain hash-pinned aiohttp before execution; merely
passing these contracts does not authorize any live DeepSeek or deployment.
"""
from __future__ import annotations

import copy
import json
import unittest
from types import SimpleNamespace

import proxy


class RequestTranslationTests(unittest.TestCase):
    def test_nonassistant_or_plain_assistant_remains_unchanged(self):
        original = {"messages": [
            {"role": "system", "reasoning_text": "opaque"},
            {"role": "user", "reasoning_text": "keep"},
            {"role": "tool", "reasoning_text": "keep"},
            {"role": "assistant", "content": "plain response"},
            "malformed-message",
        ]}
        actual = copy.deepcopy(original)
        self.assertFalse(proxy.translate_request_payload(actual))
        self.assertEqual(actual, original)

    def test_toolcalling_assistant_receives_empty_reasoning_only_when_needed(self):
        value = {"messages": [
            {"role": "assistant", "tool_calls": [{"id": "call-1"}]},
            {"role": "assistant", "tool_calls": []},
            {"role": "assistant", "tool_calls": None},
            {"role": "user", "tool_calls": [{"id": "call-2"}]},
        ]}
        self.assertTrue(proxy.translate_request_payload(value))
        self.assertEqual(value["messages"][0]["reasoning_content"], "")
        for item in value["messages"][1:]:
            self.assertNotIn("reasoning_content", item)
        self.assertFalse(proxy.translate_request_payload(value))

    def test_rename_preserves_existing_upstream_reasoning_content(self):
        value = {"messages": [
            {"role": "assistant", "reasoning_text": "SDK", "reasoning_content": "authoritative"},
            {"role": "assistant", "reasoning_text": "", "tool_calls": [{"id": "call-1"}]},
        ]}
        self.assertTrue(proxy.translate_request_payload(value))
        self.assertEqual(value["messages"][0]["reasoning_content"], "authoritative")
        self.assertEqual(value["messages"][1]["reasoning_content"], "")
        self.assertNotIn("reasoning_text", value["messages"][0])
        self.assertNotIn("reasoning_text", value["messages"][1])

    def test_malformed_messages_container_never_mutates(self):
        for messages in (None, "not a list", {}, 23):
            value = {"messages": messages}
            self.assertFalse(proxy.translate_request_payload(value))
            self.assertEqual(value["messages"], messages)


class ResponseTranslationTests(unittest.TestCase):
    def test_message_and_stream_delta_are_translated(self):
        response = {"choices": [
            {"message": {"reasoning_content": "analysis", "content": "result"}},
            {"delta": {"reasoning_content": "delta"}},
            {"message": {"content": "unchanged"}},
        ]}
        self.assertTrue(proxy.translate_response_payload(response))
        self.assertEqual(response["choices"][0]["message"],
                         {"reasoning_text": "analysis", "content": "result"})
        self.assertEqual(response["choices"][1]["delta"], {"reasoning_text": "delta"})
        self.assertFalse(proxy.translate_response_payload(response))

    def test_nonobject_choices_are_ignored(self):
        response = {"choices": [None, "bad", [], {"message": 1, "delta": None}]}
        original = copy.deepcopy(response)
        self.assertFalse(proxy.translate_response_payload(response))
        self.assertEqual(response, original)

    def test_rename_key_with_missing_key_is_noop(self):
        d = {"content": "unmodified"}
        self.assertFalse(proxy.rename_key(d, "reasoning_content", "reasoning_text"))
        self.assertEqual(d, {"content": "unmodified"})


class SSEBoundaryTests(unittest.TestCase):
    def test_json_line_and_done_control_are_handled_independently(self):
        raw = (b": keepalive\n"
               b"event: message\n"
               b"data: {\"choices\":[{\"delta\":{\"reasoning_content\":\"text\"}}]}\n\n"
               b"data: [DONE]\n\n")
        result = proxy.translate_sse_chunk(raw)
        self.assertIn(b"event: message\n", result)
        self.assertIn(b"data: [DONE]\n\n", result)
        self.assertIn(b": keepalive\n", result)
        self.assertNotIn(b"reasoning_content", result)
        lines = [x.removeprefix(b"data: ") for x in result.splitlines()
                 if x.startswith(b"data: {")]
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["choices"][0]["delta"]["reasoning_text"], "text")

    def test_malformed_sse_json_and_comments_preserved(self):
        raw = (b": status\n"
               b"data: invalid-json\n\n"
               b"data: [DONE]\n\n")
        self.assertEqual(proxy.translate_sse_chunk(raw), raw)

    def test_sse_nonobject_json_is_not_changed(self):
        raw = b"data: [1,2]\n\n"
        self.assertEqual(proxy.translate_sse_chunk(raw), raw)


class TransportBoundaryTests(unittest.TestCase):
    def test_request_hop_by_hop_headers_removed_case_insensitively(self):
        headers = {
            "CONNECTION": "close",
            "Content-Length": "12",
            "Authorization": "Bearer test-only-fixture",
            "Accept": "application/json",
            "transfer-encoding": "chunked",
            "X-Trace": "trace-id",
        }
        result = proxy.filtered_headers(headers, proxy.REQUEST_HOP_BY_HOP)
        self.assertEqual(result, {
            "Authorization": "Bearer test-only-fixture",
            "Accept": "application/json",
            "X-Trace": "trace-id",
        })

    def test_response_hop_by_hop_headers_removed(self):
        result = proxy.filtered_headers({
            "Transfer-Encoding": "chunked",
            "Content-Length": "100",
            "Content-Type": "application/json",
            "ETag": "test",
        }, proxy.RESPONSE_HOP_BY_HOP)
        self.assertEqual(result, {"Content-Type": "application/json", "ETag": "test"})

    def test_upstream_url_preserves_path_query_without_network(self):
        request = SimpleNamespace(path="/v1/chat/completions",
                                  query_string="model=deepseek&stream=true")
        self.assertEqual(
            proxy.build_upstream_url("https://api.example.test/", request),
            "https://api.example.test/v1/chat/completions?model=deepseek&stream=true",
        )
        self.assertEqual(proxy.upstream_host("https://api.example.test:8443/v1"),
                         "api.example.test:8443")


if __name__ == "__main__":
    unittest.main()
