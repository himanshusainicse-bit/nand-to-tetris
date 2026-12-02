# Nand to Tetris Capstone Project: Make the Computer Draw a Box

- **Course:** Nand to Tetris – I (ETCCNT301)
- **University:** K.R. Mangalam University
- **Student Name:** Himanshu Saini
- **Roll Number:** `2501010201`
- **Personal Number ($K$):** `01` ($K = 1$)

---

## Project Structure

```text
capstone/
├── assembler.py       # Two-pass Hack assembler (K mod 3 = 1 error reporting)
├── Box.asm            # Hack assembly program to draw/clear a 32x20 box at row 1
├── Box.hack           # Binary compiled from Box.asm using assembler.py
├── CPU.hdl            # Hack Central Processing Unit
├── Memory.hdl         # Hack Data Memory (RAM16K + Screen + Keyboard)
├── Computer.hdl       # Top-level Hack Computer (ROM32K + CPU + Memory)
├── tests/
│   ├── test_assembler.py
│   ├── test_hdl.py
│   └── test_box.py
└── README.md
```

---

## Part A — Hack Computer HDL

- **`CPU.hdl`**: Decodes 16-bit A- and C-instructions, controls `ARegister`, `DRegister`, ALU inputs/flags (`zx, nx, zy, ny, f, no`), `writeM`, all 7 jump conditions (`JGT, JEQ, JGE, JLT, JNE, JLE, JMP`), and `PC` increment/load/reset.
- **`Memory.hdl`**: Maps `0x0000–0x3FFF` (`address[14]=0`) to `RAM16K`, `0x4000–0x5FFF` (`address[14]=1, address[13]=0`) to `Screen`, and `0x6000` (`address[14]=1, address[13]=1`) to `Keyboard`.
- **`Computer.hdl`**: Connects `ROM32K`, `CPU`, and `Memory` with external `reset` control.

---

## Part B — Two-Pass Hack Assembler (`assembler.py`)

- **Pass 1:** Strips comments (`//...`) and blank lines, validates `(LABEL)` syntax, rejects predefined-symbol redefinition and duplicate labels, and records label ROM addresses.
- **Pass 2:** Translates A-instructions (`@value` in `0..32767` or valid symbols, allocating variables from RAM `16` upward) and C-instructions (`dest=comp;jump`) into 16-bit binary strings.
- **Mandatory Feature ($K \bmod 3 = 1$):** Reports invalid instructions, malformed/duplicate labels, and out-of-range addresses with their **original source line number** (e.g. `Line 7: invalid instruction ...`), refuses to write partial `.hack` output, and exits with status `1`.

### Usage

```bash
python3 assembler.py Box.asm
```

---

## Part C — Box Drawing Program (`Box.asm`)

Personal parameters for $K = 1$:
- **Starting row:** `1`
- **Height:** `20` rows (rows `1` through `20`)
- **Width:** $16 \times ((1 \bmod 4) + 1) = 32$ pixels (`2` consecutive 16-bit words per row)
- **Screen base address:** `16384`
- **Starting address:** $16384 + 32 \times 1 = 16416$
- **Ending address (exclusive):** $16416 + 20 \times 32 = 17056$

Behavior:
1. Polls `@KBD` (`RAM[24576]`) continuously.
2. When any key is pressed (`KBD != 0`), writes `-1` (black) to the 2 leftmost words of rows `1..20`.
3. When no key is pressed (`KBD == 0`), writes `0` (white) to the same 40 words.
4. Pixels outside rows `1..20`, columns `0..31` are never modified.

---

## Running Automated Tests

Ensure `python3` (and Java + the official `nand2tetris` tools directory via `NAND2TETRIS_DIR` for HDL and CPU Emulator tests) is available:

```bash
python3 -m unittest discover -s tests -v
```
