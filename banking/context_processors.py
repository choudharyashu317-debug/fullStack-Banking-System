def staff_role(request):
    """
    Adds `has_staff_role` to templates based on DB-backed groups.
    """
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"has_staff_role": False}

    has = user.groups.filter(name__in=["teller", "admin"]).exists()
    return {"has_staff_role": has}

