"""Worker entrypoint scaffold.

V1 keeps the job runner inline so local development is easy, but this file is the natural
place to add a real Redis-backed worker loop once infrastructure credentials are attached.
"""

from api.jobs import runner


def main() -> None:
    print("Worker scaffold ready. Replace this with a Redis-backed drain loop in the next iteration.")
    print(f"Current runner: {runner.__class__.__name__}")


if __name__ == "__main__":
    main()
