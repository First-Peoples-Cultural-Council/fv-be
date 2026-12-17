import pytest
from django.conf import settings
from django.core.cache import caches
from django.test import override_settings
from rest_framework.reverse import reverse
from rest_framework.test import APIClient

from backend.models.constants import Role
from backend.tests import factories
from backend.tests.test_apis.base.base_non_site_api import BaseNonSiteApiTest

TEST_CYPRESS_TOKEN = "cypress-token"
CYPRESS_HEADER = "HTTP_X_CYPRESS_TOKEN"


@pytest.mark.django_db
class TestThrottling(BaseNonSiteApiTest):
    API_LIST_VIEW = "api:site-list"

    def get_list_endpoint(self):
        return reverse(self.API_LIST_VIEW, current_app=self.APP_NAME)

    def setup_method(self):
        self.client = APIClient()
        self.site = factories.SiteFactory.create()
        self.user = factories.UserFactory.create()
        caches["throttle"].clear()

    @pytest.fixture
    def use_burst_rate(self):
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["burst"] = "3/min"
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["sustained"] = "1000/day"
        yield "settings"
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["burst"] = "200/min"
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["sustained"] = "2000/day"

    @pytest.fixture
    def use_sustained_rate(self):
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["burst"] = "1000/min"
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["sustained"] = "3/day"
        yield "settings"
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["burst"] = "200/min"
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["sustained"] = "2000/day"

    @pytest.fixture
    def use_cypress_token(self):
        with override_settings(CYPRESS_TOKEN=TEST_CYPRESS_TOKEN):
            yield

    @pytest.fixture
    def use_cypress_token_not_configured(self):
        with override_settings(CYPRESS_TOKEN=None):
            yield

    def run_throttling_test(self, user_role):
        if user_role:
            factories.MembershipFactory.create(
                user=self.user, site=self.site, role=user_role
            )
        self.client.force_authenticate(user=self.user)

        for _ in range(0, 3):
            response = self.client.get(self.get_list_endpoint())
            assert response.status_code == 200

        response = self.client.get(self.get_list_endpoint())
        assert response.status_code == 429

    def run_throttling_test_with_cypress_token(self, user_role):
        if user_role:
            factories.MembershipFactory.create(
                user=self.user, site=self.site, role=user_role
            )
        self.client.force_authenticate(user=self.user)

        for _ in range(0, 10):
            response = self.client.get(
                self.get_list_endpoint(), **{CYPRESS_HEADER: TEST_CYPRESS_TOKEN}
            )
            assert response.status_code == 200

    def run_throttling_test_with_cypress_token_anonymous(self):
        for _ in range(0, 10):
            response = self.client.get(
                self.get_list_endpoint(), **{CYPRESS_HEADER: TEST_CYPRESS_TOKEN}
            )
            assert response.status_code == 200

    @pytest.mark.usefixtures("use_burst_rate")
    @pytest.mark.parametrize(
        "user_role",
        [None, Role.MEMBER, Role.EDITOR, Role.ASSISTANT, Role.LANGUAGE_ADMIN],
    )
    def test_throttling_burst_limit(self, user_role):
        self.run_throttling_test(user_role)

    @pytest.mark.usefixtures("use_sustained_rate")
    @pytest.mark.parametrize(
        "user_role",
        [None, Role.MEMBER, Role.EDITOR, Role.ASSISTANT, Role.LANGUAGE_ADMIN],
    )
    def test_throttling_sustained_limit(self, user_role):
        self.run_throttling_test(user_role)

    @pytest.mark.usefixtures("use_burst_rate", "use_cypress_token")
    @pytest.mark.parametrize(
        "user_role",
        [None, Role.MEMBER, Role.EDITOR, Role.ASSISTANT, Role.LANGUAGE_ADMIN],
    )
    def test_throttling_burst_limit_with_cypress_token(self, user_role):
        self.run_throttling_test_with_cypress_token(user_role)

    @pytest.mark.usefixtures("use_sustained_rate", "use_cypress_token")
    @pytest.mark.parametrize(
        "user_role",
        [None, Role.MEMBER, Role.EDITOR, Role.ASSISTANT, Role.LANGUAGE_ADMIN],
    )
    def test_throttling_sustained_limit_with_cypress_token(self, user_role):
        self.run_throttling_test_with_cypress_token(user_role)

    @pytest.mark.usefixtures("use_burst_rate", "use_cypress_token")
    def test_throttling_burst_limit_with_cypress_token_anonymous(self):
        self.run_throttling_test_with_cypress_token_anonymous()

    @pytest.mark.usefixtures("use_sustained_rate", "use_cypress_token")
    def test_throttling_sustained_limit_with_cypress_token_anonymous(self):
        self.run_throttling_test_with_cypress_token_anonymous()

    @pytest.mark.usefixtures("use_burst_rate", "use_cypress_token_not_configured")
    def test_throttling_burst_limit_with_cypress_token_not_configured(self):
        self.run_throttling_test(None)

    @pytest.mark.usefixtures("use_sustained_rate", "use_cypress_token_not_configured")
    def test_throttling_sustained_limit_with_cypress_token_not_configured(self):
        self.run_throttling_test(None)

    @pytest.mark.usefixtures("use_burst_rate", "use_cypress_token")
    def test_throttling_burst_limit_invalid_cypress_token(self):
        self.client.force_authenticate(user=self.user)

        for _ in range(0, 3):
            response = self.client.get(
                self.get_list_endpoint(), **{CYPRESS_HEADER: "invalid-token"}
            )
            assert response.status_code == 200

        response = self.client.get(
            self.get_list_endpoint(), **{CYPRESS_HEADER: "invalid-token"}
        )
        assert response.status_code == 429

    @pytest.mark.usefixtures("use_sustained_rate", "use_cypress_token")
    def test_throttling_sustained_limit_invalid_cypress_token(self):
        self.client.force_authenticate(user=self.user)

        for _ in range(0, 3):
            response = self.client.get(
                self.get_list_endpoint(), **{CYPRESS_HEADER: "invalid-token"}
            )
            assert response.status_code == 200

        response = self.client.get(
            self.get_list_endpoint(), **{CYPRESS_HEADER: "invalid-token"}
        )
        assert response.status_code == 429

    @pytest.mark.usefixtures("use_burst_rate", "use_cypress_token")
    def test_throttling_with_and_without_cypress_token(self):
        for _ in range(0, 10):
            response = self.client.get(
                self.get_list_endpoint(), **{CYPRESS_HEADER: TEST_CYPRESS_TOKEN}
            )
            assert response.status_code == 200

        for _ in range(0, 3):
            response = self.client.get(self.get_list_endpoint())
            assert response.status_code == 200

        response = self.client.get(self.get_list_endpoint())
        assert response.status_code == 429
