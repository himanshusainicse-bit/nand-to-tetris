import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent


def find_nand2tetris_root() -> pathlib.Path | None:
    """Locate the official nand2tetris directory if available on the machine."""
    candidates = []
    env_dir = os.environ.get("NAND2TETRIS_DIR")
    if env_dir:
        candidates.append(pathlib.Path(env_dir))
    candidates.extend([
        pathlib.Path.home() / "nand2tetris",
        pathlib.Path("/mnt/c/Users/himan/.gemini/antigravity/brain/599b62ad-3c69-47ba-8438-745ae47867e8/scratch/n2t/nand2tetris"),
        pathlib.Path(r"C:\Users\himan\.gemini\antigravity\brain\599b62ad-3c69-47ba-8438-745ae47867e8\scratch\n2t\nand2tetris"),
    ])
    for c in candidates:
        if (c / "tools" / "CPUEmulator.bat").is_file():
            return c
    return None


def run_cpu_emulator(n2t_root: pathlib.Path, tst_path: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """Execute a .tst script using the official Nand2Tetris CPU Emulator."""
    tools = n2t_root / "tools"
    if shutil.which("java"):
        ce_sh = tools / "CPUEmulator.sh"
        return subprocess.run(
            ["sh", str(ce_sh), str(tst_path)],
            capture_output=True,
            text=True,
            timeout=60,
        )
    if shutil.which("cmd.exe"):
        win_ce = subprocess.check_output(["wslpath", "-w", str(tools / "CPUEmulator.bat")], text=True).strip()
        win_tst = subprocess.check_output(["wslpath", "-w", str(tst_path)], text=True).strip()
        return subprocess.run(
            ["cmd.exe", "/c", win_ce, win_tst],
            capture_output=True,
            text=True,
            timeout=60,
        )
    raise unittest.SkipTest("Java runtime not available for CPU Emulator")


class TestBoxProgram(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n2t_root = find_nand2tetris_root()
        if cls.n2t_root is None:
            raise unittest.SkipTest("Official nand2tetris directory not found")

    def test_box_hack_matches_assembler_output(self):
        with tempfile.TemporaryDirectory(dir=str(PROJECT_ROOT), prefix="boxasm") as tmp:
            tmp_asm = pathlib.Path(tmp) / "Box.asm"
            shutil.copy2(PROJECT_ROOT / "Box.asm", tmp_asm)
            proc = subprocess.run(
                [sys.executable, str(PROJECT_ROOT / "assembler.py"), str(tmp_asm)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            generated = tmp_asm.with_suffix(".hack").read_text(encoding="utf-8").splitlines()
            committed = (PROJECT_ROOT / "Box.hack").read_text(encoding="utf-8").splitlines()
            self.assertEqual(generated, committed)
            for line in committed:
                self.assertEqual(len(line), 16)
                self.assertTrue(set(line) <= {"0", "1"})

    def test_box_drawing_clearing_dimensions_and_boundaries(self):
        """
        Covers all 8 Box.asm test cases in the official CPU Emulator:
        1. No key pressed -> white rectangle
        2. Key pressed -> black rectangle
        3. Key released -> white rectangle
        4. Multiple press/release cycles
        5. Dimensions = 32 px (2 words) x 20 rows
        6. Starting row 1 (addr 16416) to addr 17056 (exclusive)
        7. Sentinel pixels outside the box remain unchanged
        8. Continuous execution without crashing or stopping
        """
        chunks = [
            ("BoxA", 1, 4, True, False, ["RAM[24576]", "RAM[16384]", "RAM[16385]", "RAM[16415]"] + [f"RAM[{16384 + 32*r + w}]" for r in range(1, 5) for w in (0, 1, 2)]),
            ("BoxB", 5, 9, False, False, ["RAM[24576]"] + [f"RAM[{16384 + 32*r + w}]" for r in range(5, 10) for w in (0, 1, 2)]),
            ("BoxC", 10, 14, False, False, ["RAM[24576]"] + [f"RAM[{16384 + 32*r + w}]" for r in range(10, 15) for w in (0, 1, 2)]),
            ("BoxD1", 15, 17, False, False, ["RAM[24576]"] + [f"RAM[{16384 + 32*r + w}]" for r in range(15, 18) for w in (0, 1, 2)]),
            ("BoxD2", 18, 20, False, True, ["RAM[24576]"] + [f"RAM[{16384 + 32*r + w}]" for r in range(18, 21) for w in (0, 1, 2)] + ["RAM[17056]", "RAM[17057]"]),
        ]

        with tempfile.TemporaryDirectory(dir=str(PROJECT_ROOT), prefix="boxemu") as tmp:
            tmp_dir = pathlib.Path(tmp)
            shutil.copy2(PROJECT_ROOT / "Box.hack", tmp_dir / "Box.hack")

            for name, r_start, r_end, has_head, has_tail, addrs in chunks:
                with self.subTest(chunk=name, rows=f"{r_start}..{r_end}"):
                    cols = " ".join(f"{a}%D1.6.1" for a in addrs)
                    tst = [
                        "load Box.hack,",
                        f"output-file {name}.out,",
                        f"output-list {cols};",
                        "set RAM[16384] 12345, set RAM[16385] 23456, set RAM[16415] -999,",
                        "set RAM[16418] 11111, set RAM[17026] 22222, set RAM[17056] 3333, set RAM[17057] -777,",
                        "set RAM[24576] 0, repeat 1000 { ticktock; } output;",
                        "set RAM[24576] 65, repeat 1000 { ticktock; } output;",
                        "set RAM[24576] 0, repeat 1000 { ticktock; } output;",
                        "set RAM[24576] 128, repeat 1000 { ticktock; } output;",
                        "set RAM[24576] 0, repeat 1000 { ticktock; } output;",
                    ]
                    tst_path = tmp_dir / f"{name}.tst"
                    tst_path.write_text("\n".join(tst) + "\n", encoding="utf-8")

                    proc = run_cpu_emulator(self.n2t_root, tst_path)  # type: ignore[arg-type]
                    self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

                    out_lines = (tmp_dir / f"{name}.out").read_text(encoding="utf-8").splitlines()
                    self.assertEqual(len(out_lines), 6)  # 1 header + 5 steps
                    for step, line in enumerate(out_lines[1:], 1):
                        vals = [int(x.strip()) for x in line.strip("|").split("|")]
                        kbd = vals[0]
                        expected = -1 if kbd != 0 else 0
                        idx = 1
                        if has_head:
                            self.assertEqual(vals[1:4], [12345, 23456, -999], f"Step {step} modified row 0")
                            idx = 4
                        for r in range(r_start, r_end + 1):
                            w0, w1, w2 = vals[idx : idx + 3]
                            idx += 3
                            self.assertEqual((w0, w1), (expected, expected), f"Step {step} row {r} mismatch")
                            if r == 1:
                                self.assertEqual(w2, 11111)
                            elif r == 20:
                                self.assertEqual(w2, 22222)
                            else:
                                self.assertEqual(w2, 0)
                        if has_tail:
                            self.assertEqual(vals[idx : idx + 2], [3333, -777], f"Step {step} modified row 21")


if __name__ == "__main__":
    unittest.main()
