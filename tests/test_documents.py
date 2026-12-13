import unittest
import fitz
from unittest.mock import patch
from core.document_processor import extract_pdf, make_chunks, document_id
from services.pdf_service import ingest_pdfs

class DocumentTests(unittest.TestCase):
    def test_extract_and_chunk(self):
        doc=fitz.open(); page=doc.new_page(); page.insert_text((72,72),"Research text "*40)
        data=doc.tobytes(); doc.close()
        pages=extract_pdf(data); chunks=make_chunks(pages)
        self.assertEqual(pages[0][0],1)
        self.assertTrue(chunks)
        self.assertEqual(chunks[0].metadata["page"],1)
        self.assertEqual(document_id(data),document_id(data))
    def test_invalid_pdf(self):
        with self.assertRaises(ValueError): extract_pdf(b"not a pdf")

    def test_batch_upload_processes_each_pdf_independently(self):
        with patch("services.pdf_service.ingest_pdf", side_effect=[{"id": "a"}, ValueError("bad PDF")]) as ingest:
            results = ingest_pdfs([("a.pdf", b"%PDF-a"), ("broken.pdf", b"%PDF-b")])
        self.assertEqual(ingest.call_count, 2)
        self.assertEqual(results[0]["paper"]["id"], "a")
        self.assertIsNone(results[1]["paper"])
        self.assertEqual(results[1]["error"], "bad PDF")
