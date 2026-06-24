import sys
import subprocess

def main():
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyserial"])
    print("pyserial installed successfully")

if __name__ == "__main__":
    main()
