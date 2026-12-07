# Persona 4 Golden: 32-bit ⇄ 64-bit Save Converter

Converts *Persona 4 Golden* saves between:
* **32-bit** (`216,381` bytes) — 32-bit P4G PC / PS Vita
* **64-bit** (`217,937` bytes) — 64-bit P4G PC / Nintendo Switch

Automatically fixes `.binslot` checksums and never overwrites your original files.

## Requirements
* [Python 3](https://www.python.org/downloads/) (check **"Add Python to PATH"** when installing)

## Usage

Open Command Prompt in this folder (type `cmd` in the File Explorer address bar and press Enter). Drag and drop folders or `.zip` files into the window to paste their paths.

### 32-bit (32-bit P4G PC / PS Vita) → 64-bit (64-bit P4G PC / Nintendo Switch)

**Nintendo Switch (JKSV `.zip` backup):**
```bash
python convert.py --input "path/to/32bit_saves" --switch-zip "path/to/jksv_backup.zip" --out "converted_switch.zip"
```
Copy `converted_switch.zip` to `SD:/JKSV/Persona 4 Golden/`, restore in JKSV, then save once in-game.

**Loose files (64-bit P4G PC / Switch emulator):**
```bash
python convert.py --input "path/to/32bit_saves" --out "converted_64bit"
```

### 64-bit (64-bit P4G PC / Nintendo Switch) → 32-bit (32-bit P4G PC / PS Vita) *(experimental)*

```bash
python convert.py --mode to-32bit --input "path/to/64bit_saves_or_jksv.zip" --out "converted_32bit"
```

> **Tip:** Right-click `data0001.bin` → Properties to check its size (`216,381` bytes = 32-bit, `217,937` bytes = 64-bit). Raw PS Vita saves need to be converted to 32-bit PC format first (e.g., via `p4g-saveconv`). Always keep backups.

## License
MIT
