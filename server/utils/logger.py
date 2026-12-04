import datetime


class Logger:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    TEAL = "\033[36m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    GREY = "\033[90m"

    @classmethod
    def _timestamp(cls) -> str:
        return datetime.datetime.now().strftime("%H:%M:%S")

    @classmethod
    def info(cls, message: str):
        print(f"{cls.GREY}[{cls._timestamp()}]{cls.RESET} {cls.TEAL}[INFO]{cls.RESET} {message}")

    @classmethod
    def success(cls, message: str):
        print(f"{cls.GREY}[{cls._timestamp()}]{cls.RESET} {cls.GREEN}[SUCCESS]{cls.RESET} {cls.BOLD}{message}{cls.RESET}")

    @classmethod
    def warn(cls, message: str):
        print(f"{cls.GREY}[{cls._timestamp()}]{cls.RESET} {cls.YELLOW}[WARN]{cls.RESET} {message}")

    @classmethod
    def error(cls, message: str):
        print(f"{cls.GREY}[{cls._timestamp()}]{cls.RESET} {cls.RED}[ERROR]{cls.RESET} {cls.BOLD}{message}{cls.RESET}")

    @classmethod
    def game(cls, room_code: str, message: str):
        print(f"{cls.GREY}[{cls._timestamp()}]{cls.RESET} {cls.TEAL}[ROOM {room_code}]{cls.RESET} {message}")