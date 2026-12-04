from django.db import migrations

CONTACT_ITEM = {
    "href": "/contact",
    "title": "Contact",
    "transKey": "navigation-contact",
}

DEFAULT_MENU_KEYS = ["default_site_menu", "has_app_site_menu"]


def get_about_items(menu_json):
    if not isinstance(menu_json, dict):
        return None
    about = menu_json.get("about")
    if not isinstance(about, dict) or not isinstance(about.get("itemsData"), list):
        return None
    return about


def add_contact_to_default_menus(apps, schema_editor):
    # Adds the contact item to the about section of the default site menus.
    # add_contact_to_site_menus management command handles custom site menus.
    AppJson = apps.get_model("backend", "AppJson")

    for menu in AppJson.objects.filter(key__in=DEFAULT_MENU_KEYS):
        about = get_about_items(menu.json)
        if about is None:
            continue
        if any(
            isinstance(item, dict) and item.get("href") == CONTACT_ITEM["href"]
            for item in about["itemsData"]
        ):
            continue
        about["itemsData"].append(dict(CONTACT_ITEM))
        menu.save()


def remove_contact_from_default_menus(apps, schema_editor):
    # Reverse function in case of migration rollback.
    AppJson = apps.get_model("backend", "AppJson")

    for menu in AppJson.objects.filter(key__in=DEFAULT_MENU_KEYS):
        about = get_about_items(menu.json)
        if about is None:
            continue
        about["itemsData"] = [
            item
            for item in about["itemsData"]
            if not (isinstance(item, dict) and item.get("href") == CONTACT_ITEM["href"])
        ]
        menu.save()


class Migration(migrations.Migration):

    dependencies = [
        ("backend", "0143_alter_joinrequest_status"),
    ]

    operations = [
        migrations.RunPython(
            add_contact_to_default_menus, remove_contact_from_default_menus
        ),
    ]
