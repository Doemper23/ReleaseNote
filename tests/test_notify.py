from releasenote import notify


class FakeSMTP:
    sent = []

    def __init__(self, host, port, **kw):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, user, pw):
        self.user = user

    def send_message(self, msg, to_addrs=None):
        FakeSMTP.sent.append((self.host, self.port, msg, to_addrs))


def test_gmail_defaults_and_bcc(monkeypatch):
    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTP)
    for k in ("SMTP_HOST", "SMTP_PORT", "MAIL_FROM"):
        monkeypatch.setenv(k, "")  # GitHub az üres secretet üres stringként adja át
    monkeypatch.setenv("SMTP_USER", "kuldo@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-pass")
    monkeypatch.setenv("MAIL_TO", "a@x.hu, b@y.com")
    assert notify.send_email("Tárgy", "<p>html</p>", "text")
    host, port, msg, to = FakeSMTP.sent[-1]
    assert (host, port) == ("smtp.gmail.com", 465)
    assert to == ["a@x.hu", "b@y.com"]
    assert "a@x.hu" not in msg["To"]


def test_skips_without_recipients(monkeypatch):
    monkeypatch.setenv("SMTP_USER", "kuldo@gmail.com")
    monkeypatch.setenv("MAIL_TO", "")
    assert notify.send_email("t", "h", "x") is False
