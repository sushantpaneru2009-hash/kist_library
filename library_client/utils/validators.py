def required(value: str, field: str) -> str:
    if not value or not value.strip():
        return f"{field} is required"
    return ""


def positive_int(value, field: str) -> str:
    try:
        ivalue = int(value)
        if ivalue <= 0:
            return f"{field} must be positive"
    except ValueError:
        return f"{field} must be a number"
    return ""

