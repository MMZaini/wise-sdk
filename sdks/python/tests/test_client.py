import httpx
import pytest
from wise_sdk import WiseClient, AsyncWiseClient, ApiError
from wise_sdk.generated.oauth import CreateTokenOauthRequestBody_ClientCredentials


def test_personal_tokens_and_connection_ownership():
    token = "first"
    seen = []
    def respond(request):
        assert str(request.url) == "https://api.wise-sandbox.com/2026Q4/profiles"
        seen.append(request.headers["authorization"])
        return httpx.Response(200, json=[])
    with httpx.Client(transport=httpx.MockTransport(respond), follow_redirects=True) as http:
        with WiseClient(access_token=lambda: token, httpx_client=http) as client:
            assert client.profiles.list() == []
            token = "second"
            client.profiles.list()
        assert not http.is_closed
    assert seen == ["Bearer first", "Bearer second"]


def test_oauth_does_not_use_personal_token():
    def respond(request):
        assert request.url.path == "/2026Q4/oauth/token"
        assert request.headers["authorization"] == "Basic Y2xpZW50OnNlY3JldA=="
        assert request.headers["content-type"] == "application/x-www-form-urlencoded"
        assert request.content == b"grant_type=client_credentials"
        return httpx.Response(200, json={"access_token": "new", "expires_in": 3600})
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        with WiseClient(access_token="personal", client_id="client", client_secret="secret", httpx_client=http) as client:
            assert client.oauth.create_token(request=CreateTokenOauthRequestBody_ClientCredentials()).access_token == "new"


@pytest.mark.parametrize("status", [302, 403])
def test_redirects_and_sca_are_not_replayed(status):
    seen = []
    def respond(request):
        seen.append(request)
        return httpx.Response(status, headers={"location": "https://other.test", "x-2fa-approval": "challenge"})
    with httpx.Client(transport=httpx.MockTransport(respond), follow_redirects=True) as http:
        with WiseClient(access_token="token", httpx_client=http) as client:
            with pytest.raises(ApiError) as error:
                client.profiles.list()
            assert error.value.status_code == status
            assert error.value.headers["x-2fa-approval"] == "challenge"
    assert len(seen) == 1


async def test_async_token_supplier_and_owned_connection():
    async def token():
        return "async-token"
    def respond(request):
        assert request.headers["authorization"] == "Bearer async-token"
        return httpx.Response(200, json=[])
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        async with AsyncWiseClient(access_token=token, httpx_client=http) as client:
            assert await client.profiles.list() == []
        assert not http.is_closed
    async with AsyncWiseClient(access_token="test") as client:
        owned_http = client._http
    assert owned_http.is_closed


def test_get_account_details_by_id():
    def respond(request):
        assert request.url.path == "/2026Q4/balances/account-details/9007199254740993"
        return httpx.Response(200, json={
            "id": 9007199254740993, "profileId": 2, "state": "ACTIVE", "country": "BE",
            "accountHolderName": "Example", "accountIdentification": {"beAccountIdentification": {
                "iban": "BE00000000000000", "institutionAddress": {"townName": "Example", "country": "BE", "addressLines": []},
            }},
        })

    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        with WiseClient(access_token="test", httpx_client=http) as client:
            account = client.balances.get_account_details(id=9007199254740993)
            assert account.account_identification.be_account_identification.iban == "BE00000000000000"


async def test_public_saml_calls_omit_credentials_and_preserve_xml_and_redirect_headers():
    from urllib.parse import parse_qs

    xml = '<EntityDescriptor entityID="example"/>'

    def token():
        pytest.fail("Unexpected token lookup")

    def respond(request):
        assert "authorization" not in request.headers
        if request.url.path == "/2026Q4/saml2/metadata":
            assert request.headers["accept"] == "application/samlmetadata+xml"
            return httpx.Response(200, text=xml, headers={"content-type": "application/samlmetadata+xml"})
        if request.url.path == "/2026Q4/login/saml2/sso":
            assert parse_qs(request.content)[b"SAMLResponse"] == [b"a+b="]
        else:
            assert request.url.path == "/2026Q4/saml2/authenticate/example"
        return httpx.Response(302, headers={"Location": "https://example.test/"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond), follow_redirects=True) as http:
        async with AsyncWiseClient(access_token=token, httpx_client=http, headers={"Authorization": "Bearer unexpected"}) as client:
            assert await client.saml.get_metadata() == xml
            for call in (lambda: client.saml.authenticate(registration_id="example"),
                         lambda: client.saml.consume_assertion(saml_response="a+b=")):
                with pytest.raises(ApiError) as error:
                    await call()
                assert error.value.status_code == 302
                assert error.value.headers["location"] == "https://example.test/"


def test_permissions_use_api_host_and_delivery_simulation_does_not_retry():
    requests = []

    def respond(request):
        requests.append((request.method, str(request.url)))
        return httpx.Response(200, json={"permissions": []}) if request.method == "GET" else httpx.Response(503, json={"errors": []})

    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        with WiseClient(access_token="test", max_retries=3, httpx_client=http) as client:
            assert client.cards.get_permissions(profile_id=1, card_token="abc").permissions == []
            with pytest.raises(ApiError):
                client.simulations.update_transfer_delivery(
                    transfer_id=2, delivery_update_path=["funds_available"], delivery_update="funds_available",
                )
    assert requests == [
        ("GET", "https://api.wise-sandbox.com/2026Q4/spend/profiles/1/cards/abc/spending-permissions"),
        ("POST", "https://api.wise-sandbox.com/2026Q4/simulation/transfers/2/delivery-update"),
    ]
