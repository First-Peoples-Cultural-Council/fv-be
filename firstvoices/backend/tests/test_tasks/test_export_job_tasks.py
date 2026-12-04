import csv
import io
import uuid
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.db import connection

from backend.models.files import File
from backend.models.jobs import ExportJob, JobStatus
from backend.tasks.constants import ASYNC_TASK_END_TEMPLATE, ASYNC_TASK_START_TEMPLATE
from backend.tasks.export_job_tasks import delete_old_exports, generate_export_csv
from backend.tests import factories
from backend.tests.test_apis.base.base_media_test import (
    VIMEO_VIDEO_LINK,
    YOUTUBE_VIDEO_LINK,
)
from backend.tests.test_tasks.base_task_test import IgnoreTaskResultsMixin


@pytest.mark.django_db
class TestExportJob(IgnoreTaskResultsMixin):
    TASK = generate_export_csv

    @staticmethod
    def make_es_hit(entry):
        return {
            "_id": str(entry.id),
            "_source": {
                "document_id": entry.id,
                "document_type": "DictionaryEntry",
                "site_id": entry.site.id,
            },
        }

    def get_valid_task_args(self):
        export_job = factories.ExportJobFactory.create()
        return (str(export_job.id),)

    def assert_caplog_text(self, caplog, job_id):
        assert ASYNC_TASK_START_TEMPLATE % f"ExportJob id: {job_id}" in caplog.text
        assert ASYNC_TASK_END_TEMPLATE in caplog.text

    def test_generate_export_csv_invalid_id(self, caplog):
        invalid_id = uuid.uuid4()
        with pytest.raises(ExportJob.DoesNotExist):
            generate_export_csv(str(invalid_id))

        assert ASYNC_TASK_START_TEMPLATE % f"ExportJob id: {invalid_id}" in caplog.text

    @pytest.mark.parametrize("status", [JobStatus.STARTED, JobStatus.COMPLETE])
    def test_generate_export_csv_invalid_status(self, caplog, status):
        export_job = factories.ExportJobFactory.create(status=status)
        generate_export_csv(str(export_job.id))

        self.assert_caplog_text(caplog, export_job.id)
        assert (
            "This job could not be started as it is either already running or completed."
            in caplog.text
        )

        export_job.refresh_from_db()
        assert export_job.status == JobStatus.FAILED

    def test_generate_export_csv_no_results(self, caplog):
        export_job = factories.ExportJobFactory.create()
        generate_export_csv(str(export_job.id))

        self.assert_caplog_text(caplog, export_job.id)
        assert (
            f"No results found for the export job with id {export_job.id}"
            in caplog.text
        )

        export_job.refresh_from_db()
        assert export_job.status == JobStatus.CANCELLED
        assert export_job.export_csv is None
        assert (
            f"No results found for the export job with id {export_job.id}. "
            f"Export job marked as CANCELLED."
        ) in caplog.text

    def test_generate_export_csv_exception(self, caplog):
        export_job = factories.ExportJobFactory.create()
        with patch(
            "backend.tasks.export_job_tasks.generate_export",
            side_effect=Exception("Mocked exception"),
        ):
            generate_export_csv(str(export_job.id))

        self.assert_caplog_text(caplog, export_job.id)
        assert (
            f"An error occurred while generating export for ExportJob id: {export_job.id}. "
            f"Error: Mocked exception."
        ) in caplog.text

        export_job.refresh_from_db()
        assert export_job.status == JobStatus.FAILED

    def test_generate_export_related_entry_ids(self, caplog):
        site = factories.SiteFactory.create()
        entry1 = factories.DictionaryEntryFactory.create(site=site)
        entry2 = factories.DictionaryEntryFactory.create(site=site)
        entry3 = factories.DictionaryEntryFactory.create(site=site)
        entry1.related_dictionary_entries.set([entry2, entry3])

        export_job = factories.ExportJobFactory.create(
            site=site,
            export_params={"page": 1, "page_size": 10, "start": 0},
        )

        hits = {"hits": {"hits": [self.make_es_hit(entry1)]}}
        with patch(
            "backend.tasks.export_job_tasks.get_export_search_response",
            return_value=hits,
        ):
            generate_export_csv(str(export_job.id))

        self.assert_caplog_text(caplog, export_job.id)

        export_job.refresh_from_db()
        assert export_job.status == JobStatus.COMPLETE
        assert export_job.export_csv is not None

        with export_job.export_csv.content.open("r") as f:
            rows = list(csv.DictReader(io.StringIO(f.read())))

        assert "related_entry_id_2" not in rows[0]
        assert set(rows[0]["related_entry_ids"].split(",")) == {
            str(entry2.id),
            str(entry3.id),
        }

    def test_generate_export_csv_related_video_links(self, caplog):
        site = factories.SiteFactory.create()
        entry = factories.DictionaryEntryFactory.create(site=site)
        entry.related_video_links = [YOUTUBE_VIDEO_LINK, VIMEO_VIDEO_LINK]
        entry.save()

        export_job = factories.ExportJobFactory.create(
            site=site,
            export_params={"page": 1, "page_size": 10, "start": 0},
        )

        hits = {"hits": {"hits": [self.make_es_hit(entry)]}}
        with patch(
            "backend.tasks.export_job_tasks.get_export_search_response",
            return_value=hits,
        ):
            generate_export_csv(str(export_job.id))

        self.assert_caplog_text(caplog, export_job.id)

        export_job.refresh_from_db()
        assert export_job.status == JobStatus.COMPLETE
        assert export_job.export_csv is not None

        with export_job.export_csv.content.open("r") as f:
            rows = list(csv.DictReader(io.StringIO(f.read())))

        links = rows[0]["video_embed_links"].split(",")
        assert len(links) == 2
        assert YOUTUBE_VIDEO_LINK in links
        assert VIMEO_VIDEO_LINK in links


@pytest.mark.django_db
class TestDeleteOldExportsTask(IgnoreTaskResultsMixin):
    TASK = delete_old_exports

    @pytest.fixture
    def celery_eager_no_propagation(self, settings):
        settings.CELERY_TASK_EAGER_PROPAGATES = False

    def get_valid_task_args(self):
        return None

    def get_export_job_with_csv(self):
        return factories.ExportJobFactory.create(
            export_csv=factories.FileFactory.create()
        )

    def test_no_exports_eligible_for_deletion(self, caplog):
        result = delete_old_exports.apply()
        assert result.state == "SUCCESS"

        assert (
            "No eligible export jobs found for deletion. No action taken."
            in caplog.text
        )
        assert ASYNC_TASK_START_TEMPLATE in caplog.text
        assert ASYNC_TASK_END_TEMPLATE in caplog.text

    def test_exports_eligible_for_deletion(self, caplog):
        export_job = self.get_export_job_with_csv()
        export_job.created = export_job.created - timedelta(days=8)
        export_job.save()

        result = delete_old_exports.apply()
        assert result.state == "SUCCESS"

        assert ExportJob.objects.count() == 0
        assert File.objects.count() == 0

        assert "Deleting 1 old export jobs and associated csv files." in caplog.text
        assert ASYNC_TASK_START_TEMPLATE in caplog.text
        assert ASYNC_TASK_END_TEMPLATE in caplog.text

    def test_delete_old_exports_error(self, caplog, celery_eager_no_propagation):
        export_job = self.get_export_job_with_csv()
        export_job.created = export_job.created - timedelta(days=8)
        export_job.save()

        with patch.object(
            ExportJob, "delete", side_effect=Exception("Mocked exception")
        ):
            result = delete_old_exports.apply()
            assert result.state == "FAILURE"

            assert "Error deleting old exports: Mocked exception" in caplog.text
            assert ASYNC_TASK_START_TEMPLATE in caplog.text
            assert ASYNC_TASK_END_TEMPLATE in caplog.text

    def test_delete_old_exports_invalid_fk(self, caplog):
        file = factories.FileFactory.create()
        export_job = factories.ExportJobFactory.create(export_csv=file)
        export_job.created = export_job.created - timedelta(days=8)
        export_job.save()

        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM backend_file WHERE id = %s", [file.id])

        result = delete_old_exports.apply()
        assert result.state == "SUCCESS"
        assert ExportJob.objects.count() == 0
        assert File.objects.count() == 0
        assert "Deleting 1 old export jobs and associated csv files." in caplog.text
        assert (
            f"Missing export csv file for export job {export_job.id}. Skipping file deletion."
            in caplog.text
        )
