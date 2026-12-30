"""Bounded local extractor. Invoked with isolated Python and an empty environment."""
import csv
import io
import json
import re
import sys
import zipfile


def scalar(value):
    if value.lower() in ("true", "false"):
        return "bool"
    if re.fullmatch(r"[+-]?\d+", value):
        return "int"
    try:
        float(value)
        return "float"
    except ValueError:
        return "text"


def archive(data, office=False):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries = z.infolist()
        if len(entries) > 10000:
            raise ValueError()
        if office and (sum(i.file_size for i in entries) > 64 * 1024**2 or
                       any(i.flag_bits & 1 or i.compress_type not in (0, 8) for i in entries)):
            raise ValueError()
        # Metadata only. Never open, extract or recurse into ZIP members.
        return "\n".join(f"{i.filename!r} ({i.file_size} B)" for i in entries)


def extract(kind, data):
    if kind == "zip":
        return archive(data), "ZIP"
    if kind in ("xlsx", "docx"):
        archive(data, office=True)
        if kind == "xlsx":
            import openpyxl
            book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
            lines = []
            for sheet in book:
                lines.append(sheet.title)
                for row in sheet.values:
                    lines.append("\t".join("" if v is None else str(v) for v in row))
            return "\n".join(lines), ", ".join(book.sheetnames)
        from docx import Document
        doc = Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        lines.extend("\t".join(cell.text for cell in row.cells) for table in doc.tables for row in table.rows)
        return "\n".join(lines), "DOCX"
    if kind == "pdf":
        from pypdf import PdfReader
        pdf = PdfReader(io.BytesIO(data))
        return "\n".join(p.extract_text() or "" for p in pdf.pages), f"PDF · {len(pdf.pages)}"
    text = data.decode("utf-8-sig")
    if "\x00" in text:
        raise ValueError()
    structure = ""
    if kind in ("yaml", "json"):
        if kind == "yaml":
            import yaml
            value = yaml.safe_load(text)
        else:
            value = json.loads(text)
        structure = (", ".join(f"{k}: {type(v).__name__}" for k, v in value.items())
                     if isinstance(value, dict) else type(value).__name__)
    if kind == "csv":
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = "excel"
        rows = csv.reader(io.StringIO(text), dialect)
        names = next(rows, [])
        types = [set() for _ in names]
        for row in rows:
            for column, value in zip(types, row):
                if value.strip():
                    column.add(scalar(value.strip()))
        structure = ", ".join(f"{name}: {'/'.join(sorted(t)) or '-'}" for name, t in zip(names, types))
    return text, structure


if __name__ == "__main__":
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    body, meta = extract(sys.argv[1], sys.stdin.buffer.read())
    print(json.dumps([body[:200000], meta[:2000], len(body) > 200000], ensure_ascii=False))
