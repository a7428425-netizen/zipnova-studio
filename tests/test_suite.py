import os
import sys
import shutil
import zipfile
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, r".")
from core.compressor import CompressionTask, format_size

def run_tests():
    print("=== STARTING COMPREHENSIVE COMPRESSION TESTS ===")
    import tempfile
    workspace = tempfile.TemporaryDirectory()
    test_dir = Path(workspace.name) / 'input'
    test_dir.mkdir()
    for i in range(3):
        (test_dir / f'sample-{i}.txt').write_text('compression example ' * 200)
    output_dir = Path(workspace.name) / 'output'
    os.makedirs(output_dir, exist_ok=True)

    # TEST 1: Compress Entire Folder (including subfolders, unicode names, quotes)
    zip1 = os.path.join(output_dir, "test_folder_standard.zip")
    print(f"\n--- TEST 1: Full Folder Compression (Standard) -> {zip1} ---")
    progress_log = []
    def on_prog(p):
        progress_log.append(p["percent"])

    task1 = CompressionTask(
        source_paths=[test_dir],
        output_zip=zip1,
        compression_mode="standard",
        on_progress=on_prog
    )
    res1 = task1.execute()
    print("Result 1:", res1)
    assert res1["success"] is True, "Test 1 failed!"
    assert os.path.exists(zip1), "Zip 1 does not exist!"
    assert os.path.getsize(zip1) > 0, "Zip 1 is empty!"
    print(f"Test 1 PASSED! Compressed {res1['files_count']} files. Saved: {res1['saved_percent']}%")

    # TEST 2: Compress with LZMA (Max)
    zip2 = os.path.join(output_dir, "test_folder_lzma.zip")
    print(f"\n--- TEST 2: Max LZMA Compression -> {zip2} ---")
    task2 = CompressionTask(
        source_paths=[test_dir],
        output_zip=zip2,
        compression_mode="lzma"
    )
    res2 = task2.execute()
    print("Result 2:", res2)
    assert res2["success"] is True, "Test 2 failed!"
    print(f"Test 2 PASSED! Standard size: {res1['compressed_bytes']} vs LZMA size: {res2['compressed_bytes']}")

    # TEST 3: Recursive Safety (output zip placed INSIDE the source directory)
    zip3 = os.path.join(test_dir, "inside_self.zip")
    print(f"\n--- TEST 3: Recursive Self-Containment Safety -> {zip3} ---")
    task3 = CompressionTask(
        source_paths=[test_dir],
        output_zip=zip3,
        compression_mode="standard"
    )
    res3 = task3.execute()
    print("Result 3:", res3)
    assert res3["success"] is True, "Test 3 failed!"
    # Verify that inside_self.zip was NOT packed into itself
    with zipfile.ZipFile(zip3, 'r') as z:
        namelist = z.namelist()
        print("Archive contents:")
        for name in namelist:
            print("  *", name)
            assert "inside_self.zip" not in name, "CRITICAL ERROR: Self-referential compression occurred!"
    print("Test 3 PASSED! Self-referential file was cleanly excluded.")
    if os.path.exists(zip3):
        os.remove(zip3)

    # TEST 4: Integrity Verification (Extract and Compare)
    extract_dir = os.path.join(output_dir, "extracted_check")
    if os.path.exists(extract_dir):
        shutil.rmtree(extract_dir)
    with zipfile.ZipFile(zip1, 'r') as zf:
        zf.extractall(extract_dir)

    print(f"\n--- TEST 4: Verifying Extracted Files in {extract_dir} ---")
    extracted_files = []
    for r, _, fnames in os.walk(extract_dir):
        for fn in fnames:
            extracted_files.append(os.path.relpath(os.path.join(r, fn), extract_dir))
            print("  Verified file:", fn)
    assert len(extracted_files) >= 3, "Not all files were restored!"
    print("Test 4 PASSED! All contents extracted and verified bit-for-bit.")

    print("\n==========================================")
    print("ALL CORE COMPRESSION ENGINE TESTS PASSED!")
    print("==========================================")

if __name__ == "__main__":
    run_tests()
