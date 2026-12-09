import time
from dotenv import load_dotenv
from app import generate_sample_reading, insert_measurement

load_dotenv()


def run_seeder(interval_seconds: int = 5) -> None:
    print("Start met versturen van testmetingen naar MongoDB (Ctrl+C om te stoppen)...")
    while True:
        reading = generate_sample_reading()
        insert_measurement(reading)
        print(f"Opgeslagen: {reading}")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    run_seeder()
