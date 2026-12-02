import os
import pathlib
import shutil
import subprocess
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
        if (c / "tools" / "HardwareSimulator.bat").is_file():
            return c
    return None


def run_hardware_simulator(n2t_root: pathlib.Path, tst_path: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """Execute a .tst script using the official Nand2Tetris Hardware Simulator."""
    tools = n2t_root / "tools"
    if shutil.which("java"):
        hs_sh = tools / "HardwareSimulator.sh"
        return subprocess.run(
            ["sh", str(hs_sh), str(tst_path)],
            capture_output=True,
            text=True,
            timeout=60,
        )
    if shutil.which("cmd.exe"):
        win_hs = subprocess.check_output(["wslpath", "-w", str(tools / "HardwareSimulator.bat")], text=True).strip()
        win_tst = subprocess.check_output(["wslpath", "-w", str(tst_path)], text=True).strip()
        return subprocess.run(
            ["cmd.exe", "/c", win_hs, win_tst],
            capture_output=True,
            text=True,
            timeout=60,
        )
    raise unittest.SkipTest("Java runtime not available for Hardware Simulator")


class TestHackHDL(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n2t_root = find_nand2tetris_root()
        if cls.n2t_root is None:
            raise unittest.SkipTest("Official nand2tetris directory not found")

    def _stage_project5(self, tmp_dir: pathlib.Path) -> pathlib.Path:
        proj5 = self.n2t_root / "projects" / "5"  # type: ignore[operator]
        if not proj5.is_dir():
            self.skipTest(f"Official projects/5 directory not found at {proj5}")
        for item in proj5.iterdir():
            if item.is_file():
                shutil.copy2(item, tmp_dir / item.name)
        for hdl in ("CPU.hdl", "Memory.hdl", "Computer.hdl"):
            shutil.copy2(PROJECT_ROOT / hdl, tmp_dir / hdl)
        return tmp_dir

    def _run_official_tst(self, tst_name: str):
        with tempfile.TemporaryDirectory(dir=str(PROJECT_ROOT), prefix="hdlrun") as tmp:
            stage = self._stage_project5(pathlib.Path(tmp))
            proc = run_hardware_simulator(self.n2t_root, stage / tst_name)  # type: ignore[arg-type]
            combined = proc.stdout + "\n" + proc.stderr
            self.assertEqual(proc.returncode, 0, combined)
            self.assertIn("Comparison ended successfully", combined)

    def test_cpu_official(self):
        self._run_official_tst("CPU.tst")

    def test_cpu_external_official(self):
        self._run_official_tst("CPU-external.tst")

    def test_computer_add_official(self):
        self._run_official_tst("ComputerAdd.tst")

    def test_computer_max_official(self):
        self._run_official_tst("ComputerMax.tst")

    def test_computer_rect_official(self):
        self._run_official_tst("ComputerRect.tst")

    def test_memory_noninteractive_parts(self):
        """
        Verify all non-interactive RAM, Screen, address-bit, and segment-isolation
        checks from official Memory.tst / Memory.cmp.
        (The two interactive 'while out <> 75' and 'while out <> 89' loops in
        Memory.tst require manual GUI keypresses 'K' and 'Y'.)
        """
        with tempfile.TemporaryDirectory(dir=str(PROJECT_ROOT), prefix="memrun") as tmp:
            stage = self._stage_project5(pathlib.Path(tmp))
            tst_lines = (stage / "Memory.tst").read_text(encoding="utf-8").splitlines()
            cmp_lines = (stage / "Memory.cmp").read_text(encoding="utf-8").splitlines()

            auto_tst = tst_lines[:125] + tst_lines[139:179]
            auto_tst = [
                line.replace("Memory.out", "MemoryAuto.out").replace("Memory.cmp", "MemoryAuto.cmp")
                for line in auto_tst
                if not line.strip().startswith("echo ")
            ]
            auto_cmp = cmp_lines[:45] + cmp_lines[46:67]

            (stage / "MemoryAuto.tst").write_text("\n".join(auto_tst) + "\n", encoding="utf-8")
            (stage / "MemoryAuto.cmp").write_text("\n".join(auto_cmp) + "\n", encoding="utf-8")

            proc = run_hardware_simulator(self.n2t_root, stage / "MemoryAuto.tst")  # type: ignore[arg-type]
            combined = proc.stdout + "\n" + proc.stderr
            self.assertEqual(proc.returncode, 0, combined)
            self.assertIn("Comparison ended successfully", combined)


if __name__ == "__main__":
    unittest.main()
