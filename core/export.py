from dataclasses import dataclass


DISPLAY_MODES = ("bilingual", "translated", "original")


@dataclass(frozen=True, slots=True)
class SubtitleRecord:
    chunk_id: int
    timestamp: str
    original: str
    translated: str
    begin_ms: int | None = None
    end_ms: int | None = None


def _format_srt_ms(ms: int) -> str:
    clamped = max(0, int(ms))
    hours, rem = divmod(clamped, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def _lines_for_record(record: SubtitleRecord, mode: str) -> list[str]:
    original = (record.original or "").strip()
    translated = (record.translated or "").strip()
    if translated in ("…", "[Translation Failed]"):
        translated = ""
    if mode == "translated":
        return [translated] if translated else []
    if mode == "original":
        return [original] if original else []
    lines = []
    if original:
        lines.append(original)
    if translated:
        lines.append(translated)
    return lines


def format_srt(
    records: list[SubtitleRecord],
    *,
    mode: str = "bilingual",
) -> str:
    entries = [
        (record, lines)
        for record in records
        if (lines := _lines_for_record(record, mode))
    ]
    blocks = []
    cursor_ms = 0
    for idx, (record, lines) in enumerate(entries):
        start_ms = record.begin_ms if record.begin_ms is not None else cursor_ms
        if record.end_ms is not None and record.end_ms > start_ms:
            end_ms = record.end_ms
        else:
            end_ms = start_ms + 3000
            if idx + 1 < len(entries):
                next_begin = entries[idx + 1][0].begin_ms
                if next_begin is not None and next_begin > start_ms:
                    end_ms = min(end_ms, next_begin)
        cursor_ms = max(cursor_ms, end_ms)
        blocks.append(
            f"{idx + 1}\n"
            f"{_format_srt_ms(start_ms)} --> {_format_srt_ms(end_ms)}\n"
            + "\n".join(lines)
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def format_markdown(
    records: list[SubtitleRecord],
    *,
    mode: str = "bilingual",
) -> str:
    sections = []
    for record in records:
        lines = _lines_for_record(record, mode)
        if not lines:
            continue
        ts = f"`{record.timestamp}` " if record.timestamp else ""
        if len(lines) == 2:
            sections.append(f"- {ts}{lines[0]}\n  **{lines[1]}**")
        else:
            sections.append(f"- {ts}{lines[0]}")
    if not sections:
        return ""
    return "# Live Subtitles\n\n" + "\n\n".join(sections) + "\n"


def format_plain_text(
    records: list[SubtitleRecord],
    *,
    mode: str = "bilingual",
    include_timestamps: bool = True,
) -> str:
    blocks = []
    for record in records:
        lines = _lines_for_record(record, mode)
        if not lines:
            continue
        if include_timestamps and record.timestamp:
            lines = [f"[{record.timestamp}] {lines[0]}", *lines[1:]]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)
