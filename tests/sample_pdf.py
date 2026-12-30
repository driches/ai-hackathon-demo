"""Selectable ASCII pages for the offline retrieval tests and tutorial exercises."""

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


def write_pages(path, lines):
    writer = PdfWriter()
    for words in lines:
        page = writer.add_blank_page(width=600, height=800)
        if not words:
            continue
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
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 12 Tf 40 700 Td ({words}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = content
    writer.write(path)
