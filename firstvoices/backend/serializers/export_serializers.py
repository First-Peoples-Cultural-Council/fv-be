from rest_framework import serializers

from backend.models import DictionaryEntry
from backend.serializers.base_serializers import ReadOnlyVisibilityFieldMixin
from backend.serializers.fields import CommaSeparatedIDsField, InvertedBooleanField
from backend.serializers.search_result_serializers import (
    SearchResultPrefetchMixin,
    SearchResultSerializer,
)


class DictionaryEntryExportResultSerializer(
    ReadOnlyVisibilityFieldMixin, SearchResultPrefetchMixin, serializers.ModelSerializer
):
    part_of_speech = serializers.StringRelatedField()
    categories = serializers.StringRelatedField(many=True)
    include_in_games = InvertedBooleanField(source="exclude_from_games", read_only=True)
    include_in_kids_site = InvertedBooleanField(
        source="exclude_from_kids", read_only=True
    )
    audio_ids = CommaSeparatedIDsField(source="related_audio", read_only=True)
    document_ids = CommaSeparatedIDsField(source="related_documents", read_only=True)
    video_ids = CommaSeparatedIDsField(source="related_videos", read_only=True)
    img_ids = CommaSeparatedIDsField(source="related_images", read_only=True)
    related_entry_ids = CommaSeparatedIDsField(
        source="related_dictionary_entries", read_only=True
    )
    video_embed_links = serializers.SerializerMethodField()
    external_system = serializers.SlugRelatedField(slug_field="title", read_only=True)

    @staticmethod
    def get_video_embed_links(instance):
        return ",".join(instance.related_video_links or [])

    class Meta:
        model = DictionaryEntry
        fields = (
            "id",
            "visibility",
            "title",
            "type",
            "categories",
            "translations",
            "notes",
            "acknowledgements",
            "alternate_spellings",
            "pronunciations",
            "audio_ids",
            "document_ids",
            "video_ids",
            "img_ids",
            "part_of_speech",
            "video_embed_links",
            "related_entry_ids",
            "include_in_games",
            "include_in_kids_site",
            "external_system",
        )


class DictionaryEntryExportSerializer(SearchResultSerializer):
    entry_serializer = DictionaryEntryExportResultSerializer

    @staticmethod
    def get_type(obj):
        return obj["entry"].type
