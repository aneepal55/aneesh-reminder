from dotenv import load_dotenv

from reminder_app.ui import ReminderApp


def main() -> None:
    load_dotenv()
    app = ReminderApp()
    app.mainloop()


if __name__ == "__main__":
    main()
