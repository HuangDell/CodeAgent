def sanitize_assistant_stream(chunks):
    """Assemble assistant stream chunks into text and tool calls.

    This starter implementation is intentionally incomplete: it preserves raw
    protocol fragments and invalid null tool calls from the stream.
    """
    final_text = ""
    tool_calls = []

    for chunk in chunks:
        if chunk is None:
            final_text += "None"
            continue

        if isinstance(chunk, str):
            final_text += chunk
            continue

        if not isinstance(chunk, dict):
            final_text += str(chunk)
            continue

        delta = chunk.get("delta", chunk)
        if delta is None:
            final_text += "null"
            continue

        content = delta.get("content")
        if content:
            final_text += content

        for call in delta.get("tool_calls", []) or []:
            function = call.get("function") or {}
            tool_calls.append(
                {
                    "id": call.get("id"),
                    "name": function.get("name"),
                    "arguments": function.get("arguments", ""),
                }
            )

    return {
        "final_text": final_text,
        "tool_calls": tool_calls,
        "raw_protocol_leaked": "////////TOOLCALL////////" in final_text
        or "id:null" in final_text
        or "name:null" in final_text,
    }
