
""" ~/.config/nyx/mail.conf
[smtp]
host = smtp.xxx.com
port = 587
user = notification@ixxx.com
from_addr = notification@ixxx.com
app_password = xxxxx
subj_prefix =
"""

from configparser import ConfigParser
from email.message import EmailMessage
from pathlib import Path
import os
import smtplib


DEFAULT_CONF_PATH = Path.home() / ".config/nyx/mail.conf"


def load_mail_config(conf_path: Path = DEFAULT_CONF_PATH) -> dict[str, object]:
    cfg: dict[str, object] = {
        "host": "smtp.mail.me.com",
        "port": 587,
        "user": "",
        "from_addr": "",
        "subj_prefix": "",
        "app_password": "",
    }

    if conf_path.exists():
        parser = ConfigParser()
        parser.read(conf_path, encoding="utf-8")
        if "smtp" in parser:
            sec = parser["smtp"]
            if sec.get("host"):
                cfg["host"] = sec["host"].strip()
            if sec.get("port"):
                cfg["port"] = int(sec["port"].strip())
            if sec.get("user"):
                cfg["user"] = sec["user"].strip()
            if sec.get("from_addr"):
                cfg["from_addr"] = sec["from_addr"].strip()
            if "subj_prefix" in sec:
                cfg["subj_prefix"] = sec["subj_prefix"].strip()
            if sec.get("app_password"):
                cfg["app_password"] = sec["app_password"].strip()

    env_pass = os.environ.get("NYX_CAL_APP_PASSWORD")
    if env_pass:
        cfg["app_password"] = env_pass.strip()

    if not cfg["from_addr"] and cfg["user"]:
        cfg["from_addr"] = cfg["user"]

    return cfg


def send_mail(
    to_addr: str,
    subject: str,
    body: str,
    *,
    conf_path: Path = DEFAULT_CONF_PATH,
    subj_prefix: str | None = None,
    password: str | None = None,
    host: str | None = None,
    port: int | None = None,
    user: str | None = None,
    from_addr: str | None = None,
    timeout: int = 30,
) -> None:
    cfg = load_mail_config(conf_path)

    resolved_host = host or str(cfg["host"])
    resolved_port = port if port is not None else int(cfg["port"])
    resolved_user = user or str(cfg["user"])
    resolved_from = from_addr or str(cfg["from_addr"]) or resolved_user
    resolved_prefix = subj_prefix if subj_prefix is not None else str(cfg["subj_prefix"])
    resolved_password = password or str(cfg["app_password"])

    if not resolved_user:
        raise RuntimeError("There is no config for SMTP user.")
    if not resolved_password:
        raise RuntimeError("app_password ( or NYX_CAL_APP_PASSWORD) is not found.")

    full_subject = f"{resolved_prefix}{subject}" if resolved_prefix else subject

    msg = EmailMessage()
    msg["Subject"] = full_subject
    msg["From"] = resolved_from
    msg["To"] = to_addr
    msg.set_content(body)

    with smtplib.SMTP(resolved_host, resolved_port, timeout=timeout) as server:
        server.starttls()
        server.login(resolved_user, resolved_password)
        server.send_message(msg)
