"""Real SMTP sender. In the lab, point it at a local mail catcher."""
import smtplib
from email.message import EmailMessage


class SmtpEmailSender:
    def __init__(self, host: str, port: int, sender: str, username: str | None = None,
                 password: str | None = None, use_starttls: bool = False, timeout: int = 10):
        self.host, self.port, self.sender = host, port, sender
        self.username, self.password = username, password
        self.use_starttls, self.timeout = use_starttls, timeout

    def build_message(self, recipient: str, subject: str, body: str) -> EmailMessage:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.sender, recipient, subject
        msg.set_content(body)
        return msg

    def send(self, recipient: str, subject: str, body: str) -> None:
        msg = self.build_message(recipient, subject, body)
        with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as smtp:
            if self.use_starttls:
                smtp.starttls()
            if self.username:
                smtp.login(self.username, self.password or "")
            smtp.send_message(msg)
