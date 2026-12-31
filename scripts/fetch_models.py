import subprocess
import sys


def main() -> None:
    subprocess.run([sys.executable, "-m", "voicebridge", "download-models"], check=True)


if __name__ == "__main__":
    main()
