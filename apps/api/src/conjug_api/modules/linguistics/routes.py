from typing import cast

from apiflask import APIBlueprint, abort
from flask import Response, current_app, jsonify, request
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from conjug_api.modules.linguistics.reader import (
    DictionaryEntry,
    DictionarySummary,
    LinguisticReader,
)
from conjug_api.modules.linguistics.schemas import (
    ActiveLanguageResponse,
    ActiveLanguagesResponse,
    FormResponse,
    LexemeIndexEntryResponse,
    LexemeIndexResponse,
    LexemeResponse,
    LexemeSearchQuery,
    LexemeSearchResponse,
    LexemeSummaryResponse,
    TranslationResponse,
)

linguistics = APIBlueprint("linguistics", __name__, url_prefix="/languages")


@linguistics.get("")
@linguistics.output(ActiveLanguagesResponse)
@linguistics.doc(responses={503: "Linguistic data is temporarily unavailable."})
def list_languages() -> Response:
    try:
        languages = _reader().active_languages()
    except SQLAlchemyError:
        abort(503, "Linguistic data is temporarily unavailable.")
    return _public_response(
        ActiveLanguagesResponse(
            languages=tuple(
                ActiveLanguageResponse(tag=language.tag, pack_version=language.pack_version)
                for language in languages
            )
        )
    )


@linguistics.get("/<language_tag>/lexemes")
@linguistics.input(LexemeSearchQuery, location="query", arg_name="search_query")
@linguistics.output(LexemeSearchResponse)
@linguistics.doc(
    responses={
        404: "The language has no active pack.",
        503: "Linguistic data is temporarily unavailable.",
    }
)
def search_lexemes(language_tag: str, search_query: LexemeSearchQuery) -> Response:
    reader = _reader()
    try:
        if not reader.is_active(language_tag):
            abort(404, "Language not found.")
        results = reader.search(
            language_tag,
            search_query.q,
            locale=search_query.locale,
            limit=search_query.limit,
        )
    except SQLAlchemyError:
        abort(503, "Linguistic data is temporarily unavailable.")
    return _public_response(
        LexemeSearchResponse(
            language=language_tag,
            query=search_query.q,
            results=tuple(_summary_response(result) for result in results),
        )
    )


@linguistics.get("/<language_tag>/lexeme-index")
@linguistics.output(LexemeIndexResponse)
@linguistics.doc(
    responses={
        404: "The language has no active pack.",
        503: "Linguistic data is temporarily unavailable.",
    }
)
def list_lexemes(language_tag: str) -> Response:
    try:
        entries = _reader().lexeme_index(language_tag)
    except SQLAlchemyError:
        abort(503, "Linguistic data is temporarily unavailable.")
    if entries is None:
        abort(404, "Language not found.")
    return _public_response(
        LexemeIndexResponse(
            language=language_tag,
            lexemes=tuple(
                LexemeIndexEntryResponse(
                    identifier=entry.identifier,
                    lemma=entry.lemma,
                )
                for entry in entries
            ),
        )
    )


@linguistics.get("/<language_tag>/lexemes/<identifier>")
@linguistics.output(LexemeResponse)
@linguistics.doc(
    responses={
        404: "The language or lexeme was not found.",
        503: "Linguistic data is temporarily unavailable.",
    }
)
def get_lexeme(language_tag: str, identifier: str) -> Response:
    try:
        entry = _reader().get(language_tag, identifier)
    except SQLAlchemyError:
        abort(503, "Linguistic data is temporarily unavailable.")
    if entry is None:
        abort(404, "Lexeme not found.")
    return _public_response(_entry_response(entry))


def _reader() -> LinguisticReader:
    return cast(LinguisticReader, current_app.extensions["linguistic_reader"])


def _summary_response(summary: DictionarySummary | DictionaryEntry) -> LexemeSummaryResponse:
    return LexemeSummaryResponse(
        identifier=summary.identifier,
        lemma=summary.lemma,
        group_identifier=summary.group_identifier,
        group_labels=summary.group_labels,
        source_ids=summary.source_ids,
        translations=tuple(
            TranslationResponse(locale=translation.locale, value=translation.value)
            for translation in summary.translations
        ),
    )


def _entry_response(entry: DictionaryEntry) -> LexemeResponse:
    summary = _summary_response(entry)
    return LexemeResponse(
        **summary.model_dump(),
        forms=tuple(
            FormResponse(
                value=form.value,
                slot_identifier=form.slot_identifier,
                slot_labels=form.slot_labels,
                features=form.features,
                variant_ids=form.variant_ids,
                variant_labels=form.variant_labels,
                source_ids=form.source_ids,
            )
            for form in entry.forms
        ),
    )


def _public_response(payload: BaseModel) -> Response:
    response = jsonify(payload.model_dump(mode="json"))
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=86400"
    response.add_etag()
    response.make_conditional(request)
    return response
