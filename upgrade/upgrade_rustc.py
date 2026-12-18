import re
import subprocess
import sys


def get_rustc_version():
    try:
        res = subprocess.run(
            ["rustc", "--version"], capture_output=True, text=True, check=True
        )
        match = re.search(r"rustc\s+(\d+\.\d+\.\d+)", res.stdout)
        return match.group(1) if match else "not detected"
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


def has_rustup_update():
    try:
        res = subprocess.run(
            ["rustup", "check"], capture_output=True, text=True, check=True
        )
        # rustup check の出力に "Update available" が含まれるか確認するぽよ
        return "Update available" in res.stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        # rustup check が使えない環境でも更新を試せるよう True に倒すぽよ
        return True


def execute_upgrade():
    try:
        current_version = get_rustc_version()

        if current_version and not has_rustup_update():
            print(f"🦀 rustc is already latest: {current_version}")
            return

        print(
            f"\n🐣 Current rustc version: [{current_version or 'not installed'}]"
        )
        sys.stdout.flush()

        try:
            choice = (
                input("🪿 Upgrade rustc (stable)? [y/N]: ").strip().lower()
            )
        except (KeyboardInterrupt, EOFError):
            print("\n❎ Cancelled to upgrade.")
            return

        if choice not in ["y", "yes"]:
            print("❎ Cancelled to upgrade.")
            return

        print("🔥 Updating rustc toolchain via rustup...")
        subprocess.run(["rustup", "update", "stable"], check=True)

        new_version = get_rustc_version()
        print(f"✔️ Successfully updated rustc to [{new_version}].")

    except FileNotFoundError as e:
        print(
            f"❌ Required command not found: {e.filename}",
            file=sys.stderr,
        )
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: command running {e}", file=sys.stderr)
    except Exception as e:
        print(f"❌ Unknown error in upgrade: {e}", file=sys.stderr)


if __name__ == "__main__":
    execute_upgrade()
