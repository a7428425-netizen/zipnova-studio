import sys
import os
import io
import pymupdf
from PIL import Image

sys.path.insert(0, r".")
from core.unified_engine import UnifiedEngine

def test_engine():
    print("=== TESTING UNIFIED BOOK COMPRESSION ENGINE ===")
    
    # -------------------------------------------------------------
    # TEST 1: Digital Book (Vector Text + Embedded Large Image)
    # -------------------------------------------------------------
    print("\n--- TEST 1: Digital Book (Text Preservation) ---")
    doc = pymupdf.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((50, 50), "Foreword: The Digital Architect", fontsize=16)

    img = Image.new("RGB", (1200, 1600), color=(120, 180, 240))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    p1.insert_image(pymupdf.Rect(50, 100, 450, 600), stream=buf.getvalue())

    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((50, 50), "Chapter 1: Digital Book Vector Text Preserved 100%", fontsize=14)

    test_pdf = r"./test_book_sample.pdf"
    doc.save(test_pdf)
    doc.close()

    analysis = UnifiedEngine.analyze(test_pdf)
    print("Pre-flight Analysis:", analysis["bookTypeLabel"], "| Pages:", analysis["pageCount"])

    out_pdf = r"./test_book_compressed.pdf"
    res1 = UnifiedEngine.compress([test_pdf], out_pdf, preset="balanced", grayscale=False)
    print(f"Result 1: {res1['originalSizeStr']} -> {res1['compressedSizeStr']} | Saved: {res1['savedPercent']}%")

    doc_check = pymupdf.open(out_pdf)
    text_p2 = doc_check[1].get_text().strip()
    print("Verified Extracted Text:", text_p2)
    assert "Digital Book Vector Text Preserved 100%" in text_p2, "Error: Text was lost!"
    doc_check.close()

    for f in [test_pdf, out_pdf]:
        if os.path.exists(f): os.remove(f)

    # -------------------------------------------------------------
    # TEST 2: Scanned Book (Multiple Heavy Image Pages + Grayscale)
    # -------------------------------------------------------------
    print("\n--- TEST 2: Scanned Book (Raster Downsampling + Grayscale) ---")
    doc2 = pymupdf.open()
    for i in range(3):
        p = doc2.new_page(width=595, height=842)
        im = Image.new("RGB", (1500, 2000), color=(240, 235, 220)) # aged paper color
        buf2 = io.BytesIO()
        im.save(buf2, format="JPEG", quality=95)
        p.insert_image(p.rect, stream=buf2.getvalue())

    scan_pdf = r"./test_scanned_heavy.pdf"
    doc2.save(scan_pdf)
    doc2.close()

    scan_out = r"./test_scanned_compressed.pdf"
    res2 = UnifiedEngine.compress([scan_pdf], scan_out, preset="max_saving", grayscale=True)
    print(f"Result 2: {res2['originalSizeStr']} -> {res2['compressedSizeStr']} | Saved: {res2['savedPercent']}%")
    assert res2["success"] is True
    assert res2["savedPercent"] > 40.0, "Scanned book compression should save at least 40%!"

    for f in [scan_pdf, scan_out]:
        if os.path.exists(f): os.remove(f)

    print("\n==========================================")
    print("ALL BOOK ENGINE TESTS PASSED 100%!")
    print("==========================================")

if __name__ == "__main__":
    test_engine()
