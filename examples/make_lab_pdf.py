"""Create a fictional two-page manual with selectable text for the retrieval lab."""

from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


def write_manual(path: Path):
    writer = PdfWriter()
    for line in [
        "XR-7: A solar panel supplies electricity to the navigation computer.",
        "The emergency shelter contains blankets to keep hikers warm.",
    ]:
        page = writer.add_blank_page(width=600, height=800)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")][NameObject("/Font")] = DictionaryObject(
            {NameObject("/F1"): font}
        )
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 40 700 Td ({line}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = stream
    with path.open("xb") as output:
        writer.write(output)


if __name__ == "__main__":
    target = Path("data/practice/manual.pdf")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise SystemExit(f"{target} already exists. Keeping your copy.")
    write_manual(target)
    print(target)
