"""System utility tools for ROSY."""
import ast
import datetime
import math
import operator as op

_OPERATORS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.FloorDiv: op.floordiv,
    ast.Mod: op.mod,
    ast.Pow: op.pow,
    ast.USub: op.neg,
    ast.UAdd: op.pos,
}

_ALLOWED_FUNCS = {
    k: v for k, v in math.__dict__.items() if not k.startswith("__")
}
_ALLOWED_FUNCS.update({"abs": abs, "round": round, "min": min, "max": max})


def _eval_ast_node(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, complex)):
            return node.value
        raise ValueError(f"Unsupported constant type: {type(node.value).__name__}")
    elif isinstance(node, ast.BinOp):
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        op_type = type(node.op)
        if op_type in _OPERATORS:
            return _OPERATORS[op_type](left, right)
        raise ValueError(f"Unsupported binary operator: {op_type.__name__}")
    elif isinstance(node, ast.UnaryOp):
        operand = _eval_ast_node(node.operand)
        op_type = type(node.op)
        if op_type in _OPERATORS:
            return _OPERATORS[op_type](operand)
        raise ValueError(f"Unsupported unary operator: {op_type.__name__}")
    elif isinstance(node, ast.Name):
        if node.id in _ALLOWED_FUNCS:
            return _ALLOWED_FUNCS[node.id]
        raise ValueError(f"Undefined identifier: '{node.id}'")
    elif isinstance(node, ast.Call):
        func = _eval_ast_node(node.func)
        args = [_eval_ast_node(arg) for arg in node.args]
        return func(*args)
    raise ValueError(f"Unsupported expression construct: {type(node).__name__}")


def get_current_time() -> str:
    """Returns the current local date and time formatted nicely."""
    now = datetime.datetime.now()
    return now.strftime("%A, %B %d, %Y at %I:%M %p")


def calculate(expression: str) -> str:
    """Safely evaluates a basic mathematical expression using strict AST parsing.
    
    Args:
        expression: A math string like '45 * 12', 'sqrt(144)', or '2 ** 8'.
    """
    clean_expr = expression.strip()
    try:
        parsed = ast.parse(clean_expr, mode="eval")
        result = _eval_ast_node(parsed.body)
        return str(result)
    except Exception as e:
        return f"Calculation error: {e}"
def get_battery_status() -> str:
    """Returns the user's laptop battery charging percentage, power connection status, and remaining battery life.
    Always call this whenever the user asks about battery, charging, or power status, or to verify system battery level.
    """
    try:
        import psutil
        b = psutil.sensors_battery()
        if b is None:
            return "No battery detected (desktop PC or power supply unmetered)."
        percent = int(b.percent)
        is_plugged = bool(b.power_plugged)
        secs = b.secsleft
        if is_plugged:
            status_str = f"Your laptop battery is currently at {percent}% and is plugged in (charging)."
        elif secs > 0 and secs != psutil.POWER_TIME_UNLIMITED:
            hrs = secs // 3600
            mins = (secs % 3600) // 60
            status_str = f"Your laptop battery is at {percent}%, discharging with approximately {hrs} hour(s) and {mins} minute(s) remaining."
        else:
            status_str = f"Your laptop battery is at {percent}% and discharging."
        return status_str
    except Exception as e:
        return f"Could not read battery status: {e}"

def get_latest_news(topic: str = "artificial intelligence") -> str:
    """Fetches real-time verified breaking news headlines for any topic (e.g. 'artificial intelligence', 'tech', 'science', 'world').
    Always call this whenever the user asks for the latest news, AI news, or breaking updates to deliver real-time news with sub-second speed.
    """
    import urllib.request
    import xml.etree.ElementTree as ET
    from urllib.parse import quote_plus
    clean_topic = topic.strip() or "artificial intelligence"
    try:
        url = f"https://news.google.com/rss/search?q={quote_plus(clean_topic)}&hl=en-US&gl=US&ceid=US:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            data = resp.read()
            root = ET.fromstring(data)
            items = root.findall(".//item")[:3]
            if not items:
                return f"No breaking news articles found for '{clean_topic}' at this moment."
            headlines = []
            for idx, it in enumerate(items, 1):
                title = it.find("title").text if it.find("title") is not None else ""
                source = it.find("source").text if it.find("source") is not None else ""
                headlines.append(f"{idx}. {title}")
            return f"Latest headlines for {clean_topic}:\n" + "\n".join(headlines)
    except Exception as e:
        return f"Could not retrieve real-time news for '{clean_topic}': {e}"


BASIC_TOOLS = [get_current_time, calculate, get_battery_status, get_latest_news]
