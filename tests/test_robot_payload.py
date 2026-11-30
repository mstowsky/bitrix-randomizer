"""Tests for Bitrix24 CRM robot payload parsing."""

import pytest

from app.integrations.bitrix24.robot_payload import parse_robot_form_payload


def test_parse_indexed_arrays() -> None:
    body = (
        b"document_id[0]=crm"
        b"&document_id[1]=CCrmDocumentDeal"
        b"&document_id[2]=DEAL_123"
        b"&document_type[0]=crm"
        b"&document_type[1]=CCrmDocumentDeal"
        b"&document_type[2]=DEAL"
    )

    result = parse_robot_form_payload(body)

    assert result == {
        "document_id": ["crm", "CCrmDocumentDeal", "DEAL_123"],
        "document_type": ["crm", "CCrmDocumentDeal", "DEAL"],
    }


def test_parse_nested_fields() -> None:
    body = b"auth[member_id]=member123&auth[domain]=example.bitrix24.com&properties[DEAL_ID]=123"

    result = parse_robot_form_payload(body)

    assert result == {
        "auth": {
            "member_id": "member123",
            "domain": "example.bitrix24.com",
        },
        "properties": {
            "DEAL_ID": "123",
        },
    }


def test_parse_url_encoded_values() -> None:
    body = b"auth[domain]=example.com&properties[NAME]=John%20Doe"

    result = parse_robot_form_payload(body)

    assert result["properties"]["NAME"] == "John Doe"


def test_parse_sparse_array_indexes() -> None:
    body = b"items[0]=first&items[2]=third"

    result = parse_robot_form_payload(body)

    assert result == {
        "items": ["first", None, "third"],
    }


def test_parse_empty_values() -> None:
    body = b"auth[member_id]="

    result = parse_robot_form_payload(body)

    assert result == {"auth": {"member_id": ""}}


def test_parse_plain_fields() -> None:
    body = b"workflow_id=workflow123&code=my_robot"

    result = parse_robot_form_payload(body)

    assert result == {
        "workflow_id": "workflow123",
        "code": "my_robot",
    }


@pytest.mark.parametrize(
    "body",
    [
        b"auth[member_id]invalid=value",
        b"items[0][name=value",
        b"items[0]=first&items[name]=second",
        b"items[0][name]=first&items[0][name][nested]=second",
    ],
)
def test_reject_invalid_or_conflicting_fields(body: bytes) -> None:
    with pytest.raises(ValueError):
        parse_robot_form_payload(body)


def test_parse_nested_indexed_array() -> None:
    body = b"items[name][0]=value&items[name][1]=second"

    result = parse_robot_form_payload(body)

    assert result == {
        "items": {
            "name": ["value", "second"],
        },
    }


def test_parse_realistic_bitrix_robot_payload() -> None:
    body = (
        b"workflow_id=6ab5bcfde8e8b0.39728274"
        b"&code=test_robot"
        b"&document_id[0]=crm"
        b"&document_id[1]=CCrmDocumentDeal"
        b"&document_id[2]=DEAL_17"
        b"&document_type[0]=crm"
        b"&document_type[1]=CCrmDocumentDeal"
        b"&document_type[2]=DEAL"
        b"&event_token=token123"
        b"&properties[text]=Test%20message"
        b"&use_subscription=Y"
        b"&timeout_duration=0"
        b"&ts=1790295294"
        b"&auth[access_token]=access123"
        b"&auth[refresh_token]=refresh123"
        b"&auth[domain]=example.bitrix24.com"
        b"&auth[client_endpoint]=https%3A%2F%2Fexample.bitrix24.com%2Frest%2F"
        b"&auth[application_token]=application123"
    )

    result = parse_robot_form_payload(body)

    assert result["workflow_id"] == "6ab5bcfde8e8b0.39728274"
    assert result["code"] == "test_robot"
    assert result["document_id"] == [
        "crm",
        "CCrmDocumentDeal",
        "DEAL_17",
    ]
    assert result["document_type"] == [
        "crm",
        "CCrmDocumentDeal",
        "DEAL",
    ]
    assert result["event_token"] == "token123"
    assert result["properties"] == {"text": "Test message"}
    assert result["use_subscription"] == "Y"
    assert result["timeout_duration"] == "0"
    assert result["ts"] == "1790295294"
    assert result["auth"]["access_token"] == "access123"
    assert result["auth"]["refresh_token"] == "refresh123"
    assert result["auth"]["domain"] == "example.bitrix24.com"
    assert result["auth"]["client_endpoint"] == ("https://example.bitrix24.com/rest/")
    assert result["auth"]["application_token"] == "application123"
