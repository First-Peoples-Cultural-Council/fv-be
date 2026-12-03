import pytest
from django.core.management import call_command

from backend.tests import factories


@pytest.mark.django_db
class TestAddContactToSiteMenus:

    def test_add_contact_to_site_menus(self, caplog):
        site = factories.SiteFactory.create()
        site_menu = factories.SiteMenuFactory.create(
            site=site,
            json={
                "about": {
                    "itemsData": [
                        {
                            "href": "/our-people",
                            "title": "Our People",
                            "transKey": "navigation-our-people",
                        }
                    ]
                }
            },
        )

        call_command("add_contact_to_site_menus")

        site_menu.refresh_from_db()
        assert any(
            isinstance(item, dict) and item.get("href") == "/contact"
            for item in site_menu.json["about"]["itemsData"]
        )

    def test_add_contact_to_site_menus_dry_run(self, caplog):
        site = factories.SiteFactory.create()
        site_menu = factories.SiteMenuFactory.create(
            site=site,
            json={
                "about": {
                    "itemsData": [
                        {
                            "href": "/our-people",
                            "title": "Our People",
                            "transKey": "navigation-our-people",
                        }
                    ]
                }
            },
        )

        call_command("add_contact_to_site_menus", dry_run=True)
        assert (
            f"Adding 'Contact' link to SiteMenu for site with slug {site.slug}."
            in caplog.text
        )

        site_menu.refresh_from_db()
        assert not any(
            isinstance(item, dict) and item.get("href") == "/contact"
            for item in site_menu.json["about"]["itemsData"]
        )

    def test_add_contact_to_site_menus_already_present(self, caplog):
        site = factories.SiteFactory.create()
        factories.SiteMenuFactory.create(
            site=site,
            json={
                "about": {
                    "itemsData": [
                        {
                            "href": "/our-people",
                            "title": "Our People",
                            "transKey": "navigation-our-people",
                        },
                        {
                            "href": "/contact",
                            "title": "Contact",
                            "transKey": "navigation-contact",
                        },
                    ]
                }
            },
        )

        call_command("add_contact_to_site_menus")

        assert (
            f"SiteMenu for site with slug {site.slug} already has a 'Contact' link. Skipping."
            in caplog.text
        )

    def test_add_contact_to_site_menus_no_about_section(self, caplog):
        site = factories.SiteFactory.create()
        factories.SiteMenuFactory.create(
            site=site,
            json={
                "learn": {
                    "itemsData": [
                        {
                            "href": "/our-people",
                            "title": "Our People",
                            "transKey": "navigation-our-people",
                        }
                    ]
                }
            },
        )

        call_command("add_contact_to_site_menus")

        assert (
            f"SiteMenu for site with slug {site.slug} does not have an 'about' section or 'itemsData'. Skipping."
            in caplog.text
        )
