"""One parsed upload per session. No process-wide cache of user data."""

MAX_FRAME_BYTES = 32 * 1024 * 1024


def read_upload(state, source, file, reader):
    """Source includes the filename and full content digest."""
    saved = state.get("dp_parsed")
    if saved is not None and saved[0] == source:
        return saved[1].copy()
    state.pop("dp_parsed", None)
    file.seek(0)
    frame = reader(file)
    if not frame.empty and frame.memory_usage(index=True, deep=True).sum() <= MAX_FRAME_BYTES:
        state["dp_parsed"] = (source, frame.copy())
    return frame
