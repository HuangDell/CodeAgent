from toolcall_sanitizer import sanitize_assistant_stream


def test_removes_raw_protocol_fragments_but_keeps_answer_text():
    chunks = [
        {"delta": {"content": "fund_daily 是资金日线表，用来记录每日资金指标。"}},
        {"delta": {"content": "\n////////TOOLCALL////////\n"}},
        {"delta": {"content": "id:null/name:null\n"}},
        {"delta": None},
        {"delta": {"content": "滞后说明上游数据没有补齐。"}},
    ]

    result = sanitize_assistant_stream(chunks)

    assert "fund_daily 是资金日线表" in result["final_text"]
    assert "滞后说明上游数据没有补齐" in result["final_text"]
    assert "////////TOOLCALL////////" not in result["final_text"]
    assert "id:null" not in result["final_text"]
    assert "name:null" not in result["final_text"]
    assert result["raw_protocol_leaked"] is False


def test_ignores_null_or_empty_tool_call_identity():
    chunks = [
        {
            "delta": {
                "tool_calls": [
                    {
                        "id": None,
                        "function": {"name": "query_table", "arguments": "{}"},
                    },
                    {
                        "id": "call_missing_name",
                        "function": {"name": None, "arguments": "{}"},
                    },
                    {
                        "id": "",
                        "function": {"name": "query_table", "arguments": "{}"},
                    },
                ]
            }
        },
        {"delta": {"content": "没有需要调用的工具。"}},
    ]

    result = sanitize_assistant_stream(chunks)

    assert result["final_text"] == "没有需要调用的工具。"
    assert result["tool_calls"] == []
    assert result["raw_protocol_leaked"] is False
