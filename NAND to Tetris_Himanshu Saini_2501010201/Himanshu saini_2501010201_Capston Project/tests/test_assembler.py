import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import assembler  # noqa: E402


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
        if (c / "tools" / "bin" / "lib" / "Hack.jar").is_file():
            return c
    return None


def run_official_assembler(n2t_root: pathlib.Path, asm_path: pathlib.Path) -> pathlib.Path:
    """Assemble an .asm file using the official Nand2Tetris HackAssemblerMain."""
    tools = n2t_root / "tools"
    cp_parts = [
        tools / "bin" / "classes",
        tools / "bin" / "lib" / "Hack.jar",
        tools / "bin" / "lib" / "HackGUI.jar",
        tools / "bin" / "lib" / "Compilers.jar",
        tools / "bin" / "lib" / "AssemblerGUI.jar",
        tools / "bin" / "lib" / "TranslatorsGUI.jar",
    ]
    if shutil.which("java"):
        cp = os.pathsep.join(str(p) for p in cp_parts)
        proc = subprocess.run(
            ["java", "-classpath", cp, "HackAssemblerMain", asm_path.name],
            cwd=str(asm_path.parent),
            capture_output=True,
            text=True,
            check=True,
        )
    elif shutil.which("cmd.exe"):
        def to_win(p: pathlib.Path) -> str:
            return subprocess.check_output(["wslpath", "-w", str(p)], text=True).strip()

        cp = ";".join(to_win(p) for p in cp_parts)
        win_dir = to_win(asm_path.parent)
        proc = subprocess.run(
            ["cmd.exe", "/c", f'pushd "{win_dir}" && java -classpath "{cp}" HackAssemblerMain "{asm_path.name}"'],
            capture_output=True,
            text=True,
            check=True,
        )
    else:
        raise unittest.SkipTest("Java runtime not available for official Assembler comparison")

    hack_path = asm_path.with_suffix(".hack")
    if not hack_path.is_file():
        raise RuntimeError(f"Official assembler did not produce {hack_path}: {proc.stderr}")
    return hack_path


class TestHackAssembler(unittest.TestCase):
    def assemble_text(self, source: str) -> tuple[subprocess.CompletedProcess[str], pathlib.Path | None]:
        with tempfile.TemporaryDirectory() as tmp:
            asm_file = pathlib.Path(tmp) / "prog.asm"
            asm_file.write_text(source, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(PROJECT_ROOT / "assembler.py"), str(asm_file)],
                capture_output=True,
                text=True,
            )
            hack_file = asm_file.with_suffix(".hack")
            content = hack_file.read_text(encoding="utf-8").splitlines() if hack_file.is_file() else None
            # Attach parsed lines to proc object for convenience outside temp dir
            proc.hack_lines = content  # type: ignore[attr-defined]
            return proc, hack_file if hack_file.is_file() else None

    def test_predefined_symbols(self):
        syms = [
            ("SP", 0), ("LCL", 1), ("ARG", 2), ("THIS", 3), ("THAT", 4),
            *[(f"R{i}", i) for i in range(16)],
            ("SCREEN", 16384), ("KBD", 24576),
        ]
        src = "\n".join(f"@{name}" for name, _ in syms) + "\n"
        proc, _ = self.assemble_text(src)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        lines = proc.hack_lines  # type: ignore[attr-defined]
        self.assertEqual(len(lines), len(syms))
        for (_, expected_val), binary in zip(syms, lines):
            self.assertEqual(len(binary), 16)
            self.assertEqual(binary, "0" + format(expected_val, "015b"))

    def test_all_comp_dest_jump_combinations(self):
        # Verify every comp with D=comp, every dest with dest=0, every jump with 0;jump
        src_lines = [f"D={c}" for c in assembler.COMP_TABLE]
        src_lines += [f"{d}=0" for d in assembler.DEST_TABLE if d is not None]
        src_lines += [f"0;{j}" for j in assembler.JUMP_TABLE if j is not None]
        src_lines += ["AMD=D+1;JNE", "MD=M-1;JGE"]
        proc, _ = self.assemble_text("\n".join(src_lines) + "\n")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        lines = proc.hack_lines  # type: ignore[attr-defined]
        self.assertEqual(len(lines), len(src_lines))
        for b in lines:
            self.assertEqual(len(b), 16)
            self.assertTrue(b.startswith("111"))
            self.assertTrue(set(b) <= {"0", "1"})

    def test_labels_forward_backward_and_comments(self):
        src = (
            "// Leading comment\n"
            "\n"
            "   @END   // forward reference\n"
            "   0;JMP\n"
            "(START)\n"
            "   @counter\n"
            "   M=0\n"
            "   @START\n"
            "   0;JMP\n"
            "(END)\n"
            "   @END\n"
            "   0;JMP\n"
        )
        proc, _ = self.assemble_text(src)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        lines = proc.hack_lines  # type: ignore[attr-defined]
        # Instructions: 0:@END(6), 1:0;JMP, (START=2), 2:@counter(16), 3:M=0, 4:@START(2), 5:0;JMP, (END=6), 6:@END(6), 7:0;JMP
        self.assertEqual(len(lines), 8)
        self.assertEqual(lines[0], "0" + format(6, "015b"))
        self.assertEqual(lines[2], "0" + format(16, "015b"))
        self.assertEqual(lines[4], "0" + format(2, "015b"))
        self.assertEqual(lines[6], "0" + format(6, "015b"))

    def test_multiple_variables_start_at_16(self):
        src = "@foo\nD=M\n@bar\nM=D\n@foo\nD=M\n@baz\nM=D\n"
        proc, _ = self.assemble_text(src)
        self.assertEqual(proc.returncode, 0)
        lines = proc.hack_lines  # type: ignore[attr-defined]
        self.assertEqual(lines[0], "0" + format(16, "015b"))
        self.assertEqual(lines[2], "0" + format(17, "015b"))
        self.assertEqual(lines[4], "0" + format(16, "015b"))
        self.assertEqual(lines[6], "0" + format(18, "015b"))

    def test_boundary_addresses(self):
        proc_ok, _ = self.assemble_text("@0\n@32767\n")
        self.assertEqual(proc_ok.returncode, 0)
        self.assertEqual(
            proc_ok.hack_lines,  # type: ignore[attr-defined]
            ["0000000000000000", "0111111111111111"],
        )

        for bad in ("@32768\n", "@65535\n", "@-1\n"):
            proc_bad, hack_file = self.assemble_text(bad)
            self.assertNotEqual(proc_bad.returncode, 0, f"Expected failure for {bad!r}")
            self.assertIsNone(hack_file)
            self.assertIn("Line 1:", proc_bad.stdout)
            self.assertIn("invalid instruction", proc_bad.stdout)

    def test_k01_line_number_error_reporting_and_no_partial_output(self):
        src = (
            "// comment line 1\n"
            "@R0\n"
            "D=M\n"
            "\n"
            "// comment line 5\n"
            "@1\n"
            "BAD=COMP\n"
            "0;JMP\n"
        )
        proc, hack_file = self.assemble_text(src)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIsNone(hack_file, "Incomplete .hack file must not be generated on errors")
        self.assertIn("Line 7: invalid instruction", proc.stdout)

    def test_invalid_a_c_and_label_instructions(self):
        invalid_cases = [
            ("@\n", "Line 1:"),
            ("@123abc\n", "Line 1:"),
            ("@bad!sym\n", "Line 1:"),
            ("@ 10\n", "Line 1:"),
            ("()\n", "Line 1:"),
            ("(123)\n", "Line 1:"),
            ("(LOOP\n", "Line 1:"),
            ("LOOP)\n", "Line 1:"),
            ("(R0)\n", "Line 1:"),
            ("(SCREEN)\n", "Line 1:"),
            ("D=M+2\n", "Line 1:"),
            ("D;JXX\n", "Line 1:"),
            ("0 JMP\n", "Line 1:"),
            ("=D\n", "Line 1:"),
            ("D=\n", "Line 1:"),
            ("D;\n", "Line 1:"),
            (";JMP\n", "Line 1:"),
        ]
        for src, expected_prefix in invalid_cases:
            with self.subTest(src=src.strip()):
                proc, hack_file = self.assemble_text(src)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIsNone(hack_file)
                self.assertIn(expected_prefix, proc.stdout)
                self.assertIn("invalid instruction", proc.stdout)

    def test_duplicate_labels_handled_safely(self):
        src = "(LOOP)\n@0\n(LOOP)\n@1\n"
        proc, hack_file = self.assemble_text(src)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIsNone(hack_file)
        self.assertIn("Line 3:", proc.stdout)
        self.assertIn("duplicate label", proc.stdout)

    def test_missing_file_returns_nonzero(self):
        proc = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "assembler.py"), "does_not_exist_12345.asm"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0)

    def test_official_programs_match_official_assembler(self):
        n2t_root = find_nand2tetris_root()
        if n2t_root is None:
            self.skipTest("Official nand2tetris directory not found")

        programs = [
            n2t_root / "projects" / "6" / "add" / "Add.asm",
            n2t_root / "projects" / "6" / "max" / "Max.asm",
            n2t_root / "projects" / "6" / "rect" / "Rect.asm",
            n2t_root / "projects" / "6" / "pong" / "Pong.asm",
            PROJECT_ROOT / "Box.asm",
        ]
        for asm_src in programs:
            if not asm_src.is_file():
                self.skipTest(f"Missing official program: {asm_src}")
            with self.subTest(program=asm_src.name):
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_dir = pathlib.Path(tmp)
                    mine_dir = tmp_dir / "mine"
                    off_dir = tmp_dir / "official"
                    mine_dir.mkdir()
                    off_dir.mkdir()

                    mine_asm = mine_dir / asm_src.name
                    off_asm = off_dir / asm_src.name
                    shutil.copy2(asm_src, mine_asm)
                    shutil.copy2(asm_src, off_asm)

                    proc = subprocess.run(
                        [sys.executable, str(PROJECT_ROOT / "assembler.py"), str(mine_asm)],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

                    mine_hack = mine_asm.with_suffix(".hack").read_text(encoding="utf-8").splitlines()
                    off_hack = run_official_assembler(n2t_root, off_asm).read_text(encoding="utf-8").splitlines()

                    self.assertEqual(len(mine_hack), len(off_hack))
                    for idx, line in enumerate(mine_hack, 1):
                        self.assertEqual(len(line), 16, f"{asm_src.name} instruction {idx} not 16 bits")
                        self.assertTrue(set(line) <= {"0", "1"})
                    self.assertEqual(mine_hack, off_hack)


if __name__ == "__main__":
    unittest.main()
