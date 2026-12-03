import logging

from django.core.management.base import BaseCommand

from backend.models.sites import SiteMenu


class Command(BaseCommand):
    help = "Add the 'Contact' link to custom site menus."

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.logger = logging.getLogger(__name__)

    def add_arguments(self, parser):

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="If set, the command will simulate the update without making any changes to the database, "
            "and will log the results instead.",
            default=False,
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]

        custom_site_menus = SiteMenu.objects.all()
        for menu in custom_site_menus:
            if "about" in menu.json and "itemsData" in menu.json["about"]:
                if any(
                    isinstance(item, dict) and item.get("href") == "/contact"
                    for item in menu.json["about"]["itemsData"]
                ):
                    self.logger.info(
                        f"SiteMenu for site with slug {menu.site.slug} already has a 'Contact' link. Skipping."
                    )
                else:
                    self.logger.info(
                        f"Adding 'Contact' link to SiteMenu for site with slug {menu.site.slug}."
                    )
                    if not dry_run:
                        menu.json["about"]["itemsData"].append(
                            {
                                "href": "/contact",
                                "title": "Contact",
                                "transKey": "navigation-contact",
                            }
                        )
                        menu.save(set_modified_date=False)
            else:
                self.logger.warning(
                    f"SiteMenu for site with slug {menu.site.slug} does not have an "
                    f"'about' section or 'itemsData'. Skipping."
                )
