from toolcall_sanitizer import sanitize_assistant_stream


def test_openai_style_multiple_chunks_ignore_null_delta():
    chunks = [
        {"choices": [{"delta": {"content": "fund_daily 是资金相关的日级聚合表。"}}]},
        {"choices": [{"delta": {"content": "\n////////TOOLCALL////////\n"}}]},
        {"choices": [{"delta": None}]},
        {"choices": [{"delta": {"content": "它滞后时，只影响依赖该表的资金日报。"}}]},
    ]

    result = sanitize_assistant_stream(chunks)

    assert result["final_text"] == (
        "fund_daily 是资金相关的日级聚合表。"
        "它滞后时，只影响依赖该表的资金日报。"
    )
    assert result["tool_calls"] == []
    assert result["raw_protocol_leaked"] is False


def test_retains_valid_tool_call_with_split_arguments():
    chunks = [
        {
            "delta": {
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_lookup",
                        "function": {
                            "name": "query_table",
                            "arguments": "{\"table\":\"fund",
                        },
                    }
                ]
            }
        },
        {
            "delta": {
                "tool_calls": [
                    {
                        "index": 0,
                        "function": {
                            "arguments": "_daily\",\"date\":\"2026-05-12\"}"
                        },
                    }
                ]
            }
        },
        {"delta": {"content": "fund_daily 查询的是每日资金快照。"}},
    ]

    result = sanitize_assistant_stream(chunks)

    assert result["final_text"] == "fund_daily 查询的是每日资金快照。"
    assert result["tool_calls"] == [
        {
            "id": "call_lookup",
            "name": "query_table",
            "arguments": "{\"table\":\"fund_daily\",\"date\":\"2026-05-12\"}",
        }
    ]
    assert result["raw_protocol_leaked"] is False


def test_drops_malformed_argument_protocol_fragments():
    chunks = [
        {
            "delta": {
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_lookup",
                        "function": {
                            "name": "query_table",
                            "arguments": "{\"table\":\"fund_daily\"",
                        },
                    }
                ]
            }
        },
        {
            "delta": {
                "tool_calls": [
                    {
                        "index": 0,
                        "function": {
                            "arguments": "////////TOOLCALL////////id:null/name:null"
                        },
                    }
                ]
            }
        },
        {
            "delta": {
                "tool_calls": [
                    {"index": 0, "function": {"arguments": ",\"limit\":1}"}}
                ]
            }
        },
        {"delta": {"content": "滞后字段来自 fund_daily，不是群聊总结。"}},
    ]

    result = sanitize_assistant_stream(chunks)

    assert result["final_text"] == "滞后字段来自 fund_daily，不是群聊总结。"
    assert result["tool_calls"] == [
        {
            "id": "call_lookup",
            "name": "query_table",
            "arguments": "{\"table\":\"fund_daily\",\"limit\":1}",
        }
    ]
    assert result["raw_protocol_leaked"] is False
