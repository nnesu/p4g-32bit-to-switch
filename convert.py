#!/usr/bin/env python3
"""
Convert Persona 4 Golden saves between:
  - 32-bit format (216,381 bytes / 0x34D3D — original 2020 PC release)
  - 64-bit format (217,937 bytes / 0x35351 — 2023+ PC, Nintendo Switch, and consoles)

Pure Python 3 standard library — no external dependencies required.
"""

import argparse
import hashlib
import struct
import sys
import zipfile
from pathlib import Path

SIZE_32BIT = 0x34D3D        # 216,381 bytes (legacy 32-bit PC)
SIZE_64BIT = 0x35351        # 217,937 bytes (64-bit PC / Nintendo Switch / Console)
INSERT_OFFSET = 0x19D10
AFTER_EXTRA_OFFSET = 0x1A324
BINSLOT_SIZE = 884

# Two TLV chunks added in the 2023 64-bit / multiplatform save format:
#   Tag 0x00000014: length 0x0004 + 4 zero bytes    (12 bytes)
#   Tag 0x00000015: length 0x0600 + 1536 zero bytes (1,544 bytes)
# Total inserted/removed: 1,556 bytes (0x614)
EXTRA_CHUNKS = (
    struct.pack("<II", 0x00000014, 0x00000004) + (b"\x00" * 0x0004) +
    struct.pack("<II", 0x00000015, 0x00000600) + (b"\x00" * 0x0600)
)

SWITCH_KEEP_FILES = (".nx_save_meta.bin", "P4G.ini", "system.bin", "system.binslot")


def convert_32_to_64(data: bytes, filename: str) -> bytes:
    """Upgrade a 32-bit P4G dataXXXX.bin (216,381 bytes) to 64-bit (217,937 bytes)."""
    if len(data) == SIZE_64BIT:
        raise ValueError(
            f"{filename} is already {SIZE_64BIT} bytes (64-bit format)."
        )
    if len(data) != SIZE_32BIT:
        raise ValueError(
            f"{filename}: expected {SIZE_32BIT} bytes (32-bit), got {len(data)}."
        )

    tag_before, len_before = struct.unpack_from("<II", data, 0x19CE0)
    tag_at_insert, _ = struct.unpack_from("<II", data, INSERT_OFFSET)
    if tag_before != 0x13 or len_before != 0x28 or tag_at_insert != 0x10000001:
        raise ValueError(
            f"{filename}: unexpected 32-bit TLV layout "
            f"(0x19CE0={tag_before:#x}/{len_before:#x}, 0x19D10={tag_at_insert:#x})."
        )

    out = data[:INSERT_OFFSET] + EXTRA_CHUNKS + data[INSERT_OFFSET:]
    assert len(out) == SIZE_64BIT
    return out


def convert_64_to_32(data: bytes, filename: str) -> bytes:
    """Downgrade a 64-bit P4G dataXXXX.bin (217,937 bytes) to 32-bit (216,381 bytes)."""
    if len(data) == SIZE_32BIT:
        raise ValueError(
            f"{filename} is already {SIZE_32BIT} bytes (32-bit format)."
        )
    if len(data) != SIZE_64BIT:
        raise ValueError(
            f"{filename}: expected {SIZE_64BIT} bytes (64-bit), got {len(data)}."
        )

    tag_13, len_13 = struct.unpack_from("<II", data, 0x19CE0)
    tag_14, len_14 = struct.unpack_from("<II", data, INSERT_OFFSET)
    tag_15, len_15 = struct.unpack_from("<II", data, 0x19D1C)
    tag_after, _ = struct.unpack_from("<II", data, AFTER_EXTRA_OFFSET)
    if (
        tag_13 != 0x13 or len_13 != 0x28 or
        tag_14 != 0x14 or len_14 != 0x04 or
        tag_15 != 0x15 or len_15 != 0x600 or
        tag_after != 0x10000001
    ):
        raise ValueError(
            f"{filename}: unexpected 64-bit TLV layout "
            f"(0x19D10={tag_14:#x}/{len_14:#x}, 0x19D1C={tag_15:#x}/{len_15:#x}, 0x1A324={tag_after:#x})."
        )

    out = data[:INSERT_OFFSET] + data[AFTER_EXTRA_OFFSET:]
    assert len(out) == SIZE_32BIT
    return out


def update_binslot(slot_bytes: bytes, new_bin: bytes, filename: str) -> bytes:
    """Recalculate both MD5 checksums inside a P4G dataXXXX.binslot file."""
    if len(slot_bytes) != BINSLOT_SIZE or slot_bytes[:8] != b"SAVE0001":
        raise ValueError(
            f"{filename}: unexpected binslot header or size ({len(slot_bytes)} bytes)."
        )

    slot = bytearray(slot_bytes)
    # 0x08..0x18: MD5(slot[0x28:] + b"P4GOLDEN")
    slot[0x08:0x18] = hashlib.md5(bytes(slot[0x28:]) + b"P4GOLDEN").digest()
    # 0x18..0x28: MD5(dataXXXX.bin)
    slot[0x18:0x28] = hashlib.md5(new_bin).digest()
    return bytes(slot)


def read_slots_from_source(source: Path) -> list[tuple[str, bytes, bytes]]:
    """Load matching dataXXXX.bin and dataXXXX.binslot pairs from a folder or .zip file."""
    pairs = []
    if source.is_file() and source.suffix.lower() == ".zip":
        with zipfile.ZipFile(source, "r") as z:
            names = set(z.namelist())
            for i in range(1, 17):
                bin_name = f"data{i:04d}.bin"
                slot_name = f"data{i:04d}.binslot"
                if bin_name in names and slot_name in names:
                    pairs.append((f"data{i:04d}", z.read(bin_name), z.read(slot_name)))
    else:
        for i in range(1, 17):
            bin_path = source / f"data{i:04d}.bin"
            slot_path = source / f"data{i:04d}.binslot"
            if bin_path.exists() and slot_path.exists():
                pairs.append((f"data{i:04d}", bin_path.read_bytes(), slot_path.read_bytes()))
    return pairs


def convert_to_jksv_zip(
    source: Path, switch_zip: Path, out_zip: Path, force: bool
) -> None:
    if out_zip.exists() and not force:
        raise FileExistsError(f"Output file already exists (use --force to overwrite): {out_zip}")

    pairs = read_slots_from_source(source)
    if not pairs:
        raise FileNotFoundError(f"No dataXXXX.bin + .binslot pairs found in: {source}")

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(switch_zip, "r") as zin, \
         zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zout:

        existing_in_zip = set(zin.namelist())
        for name in SWITCH_KEEP_FILES:
            if name in existing_in_zip:
                zout.writestr(name, zin.read(name))
                print(f"  [kept]      {name} (from Nintendo Switch backup)")

        for stem, raw_bin, raw_slot in pairs:
            bin_name = f"{stem}.bin"
            slot_name = f"{stem}.binslot"
            new_bin = convert_32_to_64(raw_bin, bin_name)
            new_slot = update_binslot(raw_slot, new_bin, slot_name)
            zout.writestr(bin_name, new_bin)
            zout.writestr(slot_name, new_slot)
            print(f"  [converted] {bin_name} ({len(raw_bin)} -> {len(new_bin)} bytes) + {slot_name}")

    print(f"\nDone! Restorable JKSV backup written to:\n  {out_zip}")


def convert_to_folder(source: Path, out_dir: Path, mode: str, force: bool) -> None:
    if out_dir.exists() and any(out_dir.iterdir()) and not force:
        raise FileExistsError(f"Output directory is not empty (use --force to overwrite): {out_dir}")

    pairs = read_slots_from_source(source)
    if not pairs:
        raise FileNotFoundError(f"No dataXXXX.bin + .binslot pairs found in: {source}")

    converter = convert_32_to_64 if mode == "to-64bit" else convert_64_to_32
    out_dir.mkdir(parents=True, exist_ok=True)
    for stem, raw_bin, raw_slot in pairs:
        bin_name = f"{stem}.bin"
        slot_name = f"{stem}.binslot"
        new_bin = converter(raw_bin, bin_name)
        new_slot = update_binslot(raw_slot, new_bin, slot_name)
        (out_dir / bin_name).write_bytes(new_bin)
        (out_dir / slot_name).write_bytes(new_slot)
        print(f"  [converted] {bin_name} ({len(raw_bin)} -> {len(new_bin)} bytes) + {slot_name}")

    print(f"\nDone! Converted saves written to:\n  {out_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert Persona 4 Golden saves between 32-bit (216,381 bytes) and 64-bit (217,937 bytes) formats."
    )
    parser.add_argument(
        "--mode",
        choices=("to-64bit", "to-32bit"),
        default="to-64bit",
        help="Conversion direction: 'to-64bit' (default) upgrades 32-bit saves for 64-bit PC / Nintendo Switch; 'to-32bit' downgrades 64-bit saves for legacy 32-bit PC.",
    )
    parser.add_argument(
        "--input", "--pc-dir",
        dest="input_path",
        required=True,
        type=Path,
        help="Path to your save folder (or JKSV .zip when using --mode to-32bit).",
    )
    parser.add_argument(
        "--switch-zip",
        type=Path,
        help="(Optional, to-64bit only) Path to an existing JKSV Nintendo Switch backup .zip to build a ready-to-restore Switch backup.",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Output .zip path (when using --switch-zip) or output folder path.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing output file or non-empty output folder.",
    )

    args = parser.parse_args()

    try:
        if args.switch_zip:
            if args.mode != "to-64bit":
                raise ValueError("--switch-zip can only be used with --mode to-64bit.")
            convert_to_jksv_zip(args.input_path, args.switch_zip, args.out, args.force)
        else:
            convert_to_folder(args.input_path, args.out, args.mode, args.force)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
