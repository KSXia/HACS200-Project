import re
import warnings
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class SessionData:
    container_name: str
    ip: str
    config: str
    duration: float
    num_commands: int
    leave_reason: str


@dataclass
class SessionDataError:
    reason: str


def extract_session_data(
    leave_reason_file: Path,
    mitm_log_file: Path,
    config_file: Path,
    logins_file: Path,
    container_name: str,
) -> SessionData | SessionDataError:
    if not config_file.is_file():
        warnings.warn(f"config file does not exist or is not a file: {config_file}")
        return SessionDataError(reason="config file does not exist or is not a file")
    if not logins_file.is_file():
        warnings.warn(f"logins file does not exist or is not a file: {logins_file}")
        return SessionDataError(reason="logins file does not exist or is not a file")
    if not mitm_log_file.is_file():
        warnings.warn(f"mitm log file does not exist or is not a file: {mitm_log_file}")
        return SessionDataError(reason="mitm log file does not exist or is not a file")
    if not leave_reason_file.is_file():
        warnings.warn(
            f"leave reason file does not exist or is not a file: {leave_reason_file}"
        )
        return SessionDataError(
            reason="leave reason file does not exist or is not a file"
        )

    with logins_file.open("r") as f:
        login_line = f.readline().strip()

    if not login_line:
        warnings.warn("[replace] no login line")
        return SessionDataError(reason="[replace] no login line")

    login_line_parts = login_line.split(";")

    if len(login_line_parts) < 2:
        warnings.warn("[replace] not enough login line parts")
        return SessionDataError(reason="[replace] not enough login line parts")

    try:
        login_time = datetime.strptime(
            login_line_parts[0].strip(), "%Y-%m-%d %H:%M:%S.%f"
        )
    except ValueError:
        warnings.warn("[replace] login time value error")
        return SessionDataError(reason="[replace] login time value error")

    ip = login_line_parts[1].strip()
    if not ip:
        warnings.warn("[replace] no ip")
        return SessionDataError(reason="[replace] no ip")

    with config_file.open("r") as f:
        config = f.read().strip()

    with leave_reason_file.open("r") as f:
        leave_reason = f.read().strip()

    commands = 0
    last_command_time = None
    close_time = None

    with mitm_log_file.open("r") as f:
        for line in f:
            command = COMMAND_LINE.match(line)
            closed = CLOSED_LINE.match(line)
            if command:
                commands += count_commands(command.group(1))
                ts_str = line.split(" - ")[0].strip()
                try:
                    last_command_time = datetime.strptime(
                        ts_str, "%Y-%m-%d %H:%M:%S.%f"
                    )
                except ValueError:
                    pass
            if closed:
                ts_str = line.split(" - ")[0].strip()
                try:
                    close_time = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S.%f")
                except ValueError:
                    pass

    if leave_reason == "attacker left":
        if close_time is None:
            warnings.warn("[replace] no close time")
            return SessionDataError(reason="[replace] no close time")
        duration = (close_time - login_time).total_seconds()
    elif leave_reason == "idle timeout":
        if last_command_time is None:
            if close_time is None:
                warnings.warn("[replace] no close time or last command time")
                return SessionDataError(
                    reason="[replace] no close time or last command time"
                )
            else:
                duration = (close_time - login_time).total_seconds() - 60
        else:
            duration = (last_command_time - login_time).total_seconds()
    elif leave_reason == "session timeout":
        if last_command_time is None:
            warnings.warn("[replace] no last command time")
            return SessionDataError(reason="[replace] no last command time")
        duration = (last_command_time - login_time).total_seconds()
    else:
        warnings.warn("[replace] invliad leave reason")
        return SessionDataError(reason="[replace] invliad leave reason")

    if duration > 300:
        warnings.warn("[replace] duration > 300")
        return SessionDataError(reason="[replace] duration > 300")
    if duration < 0:
        warnings.warn("[replace] duration < 0")
        return SessionDataError(reason="[replace] duration < 0")

    return SessionData(
        container_name=container_name,
        ip=ip,
        config=config,
        duration=duration,
        num_commands=commands,
        leave_reason=leave_reason,
    )


# Anchored to MITM's own log prefix so text an attacker typed can't look like one of these lines
LOG_PREFIX = r"^\S+ \S+ - (?:\[[^\]]+\] )*"
COMMAND_LINE = re.compile(
    LOG_PREFIX
    + r"[^:]*?(?:line from reader|Non-interactive command|Noninteractive mode attacker command): ?(.*)$"
)
CLOSED_LINE = re.compile(LOG_PREFIX + r"Attacker closed connection\s*$")

# Shell words that only give structure to a command list and aren't commands themselves
SHELL_KEYWORDS = {"do", "done", "then", "else", "fi", "esac", "!"}


def split_commands(command_line):
    """Split a shell line into its separate commands.

    Splits on ; && || | |& & and newlines, but only outside quotes, $(...), `...`, ${...},
    and [[ ... ]]. A comment ends the line. Redirections like 2>&1, &>file and >|file don't split.
    """
    segments = []
    current = []
    stack = []  # quotes and substitutions that are still open
    i = 0
    n = len(command_line)

    def end_segment():
        segments.append("".join(current))
        current.clear()

    while i < n:
        c = command_line[i]
        top = stack[-1] if stack else None
        two = command_line[i : i + 2]

        if c == "\\":
            current.append(command_line[i : i + 2])
            i += 2
        elif c == "'" and top != '"':
            end = command_line.find("'", i + 1)
            end = n if end == -1 else end + 1
            current.append(command_line[i:end])
            i = end
        elif c in ('"', "`"):
            if top == c:
                stack.pop()
            else:
                stack.append(c)
            current.append(c)
            i += 1
        elif two in ("$(", "${"):
            stack.append(two)
            current.append(two)
            i += 2
        elif top == '"':
            current.append(c)
            i += 1
        elif c == "(" and stack:
            stack.append("(")
            current.append(c)
            i += 1
        elif c == ")" and top in ("$(", "("):
            stack.pop()
            current.append(c)
            i += 1
        elif c == "}" and top == "${":
            stack.pop()
            current.append(c)
            i += 1
        elif two == "]]" and top == "[[":
            stack.pop()
            current.append(two)
            i += 2
        elif stack:
            current.append(c)
            i += 1
        elif two == "[[" and (i == 0 or command_line[i - 1] in " \t;&|("):
            stack.append("[[")
            current.append(two)
            i += 2
        elif c == "#" and (i == 0 or command_line[i - 1] in " \t;&|()"):
            break
        elif c in ";\n\r":
            end_segment()
            i += 1
        elif two in ("&&", "||", "|&"):
            end_segment()
            i += 2
        elif c == "|" and command_line[i - 1 : i] != ">":
            end_segment()
            i += 1
        elif (
            c == "&"
            and command_line[i - 1 : i] not in ("<", ">")
            and command_line[i + 1 : i + 2] != ">"
        ):
            end_segment()
            i += 1
        else:
            current.append(c)
            i += 1

    end_segment()
    return [segment.strip() for segment in segments if _is_command(segment)]


def _is_command(segment):
    words = [word.strip("(){}") for word in segment.split()]
    return any(word and word not in SHELL_KEYWORDS for word in words)


def count_commands(command_line):
    return len(split_commands(command_line))
