import asyncio
from unittest.mock import Mock

import pytest
from graphql import GraphQLError, parse
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from ariadne import SubscriptionType, make_executable_schema
from ariadne.asgi import GraphQL
from ariadne.asgi.handlers import GraphQLWSHandler
from ariadne.asgi.handlers.base import SUBSCRIPTIONS_LIMIT_ERROR
from ariadne.exceptions import WebSocketConnectionError

from .websocket_utils import wait_for_condition


def test_field_can_be_subscribed_using_websocket_connection(client):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {"query": "subscription { ping }"},
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "test1"})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_COMPLETE
        assert response["id"] == "test1"
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_field_can_be_subscribed_using_unnamed_operation_in_websocket_connection(
    client,
):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": None,
                    "query": "subscription { ping }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "test1"})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_COMPLETE
        assert response["id"] == "test1"
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_field_can_be_subscribed_using_named_operation_in_websocket_connection(client):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "PingTest",
                    "query": "subscription PingTest { ping }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "test1"})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_COMPLETE
        assert response["id"] == "test1"
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_query_can_be_executed_using_websocket_connection(client):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test2",
                "payload": {
                    "operationName": None,
                    "query": "query Hello($name: String){ hello(name: $name) }",
                    "variables": {"name": "John"},
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test2"
        assert response["payload"]["data"] == {"hello": "Hello, John!"}
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_mutation_can_be_executed_using_websocket_connection(client):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test2",
                "payload": {
                    "operationName": None,
                    "query": "mutation($text: String!) { echo(text: $text) }",
                    "variables": {"text": "John"},
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test2"
        assert response["payload"]["data"] == {"echo": "Echo: John"}
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_custom_query_parser_is_used_for_subscription_over_websocket(
    schema,
):
    mock_parser = Mock(return_value=parse("subscription { testContext }"))
    websocket_handler = GraphQLWSHandler()
    app = GraphQL(
        schema,
        query_parser=mock_parser,
        context_value={"test": "I'm context"},
        root_value={"test": "I'm root"},
        websocket_handler=websocket_handler,
    )

    with TestClient(app).websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test2",
                "payload": {
                    "operationName": None,
                    "query": "subscription { testRoot }",
                    "variables": None,
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test2"
        assert response["payload"]["data"] == {"testContext": "I'm context"}
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


@pytest.mark.parametrize(
    ("errors"),
    [
        ([]),
        ([GraphQLError("Nope")]),
    ],
)
def test_custom_query_validator_is_used_for_subscription_over_websocket(schema, errors):
    mock_validator = Mock(return_value=errors)
    websocket_handler = GraphQLWSHandler()
    app = GraphQL(
        schema,
        query_validator=mock_validator,
        context_value={"test": "I'm context"},
        root_value={"test": "I'm root"},
        websocket_handler=websocket_handler,
    )

    with TestClient(app).websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test2",
                "payload": {
                    "operationName": None,
                    "query": "subscription { testRoot }",
                    "variables": None,
                },
            }
        )
        response = ws.receive_json()
        if not errors:
            assert response["type"] == GraphQLWSHandler.GQL_DATA
            assert response["id"] == "test2"
            assert response["payload"]["data"] == {"testRoot": "I'm root"}
        else:
            assert response["type"] == GraphQLWSHandler.GQL_ERROR
            assert response["id"] == "test2"
            assert response["payload"]["message"] == "Nope"
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_custom_query_parser_is_used_for_query_over_websocket(
    schema,
):
    mock_parser = Mock(return_value=parse("query { testContext }"))
    websocket_handler = GraphQLWSHandler()
    app = GraphQL(
        schema,
        query_parser=mock_parser,
        context_value={"test": "I'm context"},
        root_value={"test": "I'm root"},
        websocket_handler=websocket_handler,
    )

    with TestClient(app).websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test2",
                "payload": {
                    "operationName": None,
                    "query": "query { testRoot }",
                    "variables": None,
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test2"
        assert response["payload"]["data"] == {"testContext": "I'm context"}
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


@pytest.mark.parametrize(
    ("errors"),
    [
        ([]),
        ([GraphQLError("Nope")]),
    ],
)
def test_custom_query_validator_is_used_for_query_over_websocket(schema, errors):
    mock_validator = Mock(return_value=errors)
    websocket_handler = GraphQLWSHandler()
    app = GraphQL(
        schema,
        query_validator=mock_validator,
        context_value={"test": "I'm context"},
        root_value={"test": "I'm root"},
        websocket_handler=websocket_handler,
    )

    with TestClient(app).websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test2",
                "payload": {
                    "operationName": None,
                    "query": "query { testRoot }",
                    "variables": None,
                },
            }
        )
        response = ws.receive_json()
        if errors:
            assert response["type"] == GraphQLWSHandler.GQL_DATA
            assert response["id"] == "test2"
            assert response["payload"]["errors"] == [{"message": "Nope"}]
        else:
            assert response["type"] == GraphQLWSHandler.GQL_DATA
            assert response["id"] == "test2"
            assert response["payload"]["data"] == {"testRoot": "I'm root"}
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_immediate_disconnect(client):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_stop(client):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {"query": "subscription { ping }"},
            }
        )
        ws.receive_json()
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "test1"})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_COMPLETE
        assert response["id"] == "test1"
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_custom_websocket_on_connect_is_called(schema):
    test_payload = None

    def on_connect(websocket, payload):
        assert payload == test_payload
        websocket.scope["payload"] = payload

    websocket_handler = GraphQLWSHandler(on_connect=on_connect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        assert ws.scope["payload"] == test_payload
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_custom_websocket_on_connect_is_called_with_payload(schema):
    test_payload = {"test": "ok"}

    def on_connect(websocket, payload):
        assert payload == test_payload
        websocket.scope["payload"] = payload

    websocket_handler = GraphQLWSHandler(on_connect=on_connect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json(
            {"type": GraphQLWSHandler.GQL_CONNECTION_INIT, "payload": test_payload}
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        assert ws.scope["payload"] == test_payload
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_custom_websocket_on_connect_is_awaited_if_its_async(schema):
    test_payload = {"test": "ok"}

    async def on_connect(websocket, payload):
        assert payload == test_payload
        websocket.scope["payload"] = payload

    websocket_handler = GraphQLWSHandler(on_connect=on_connect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json(
            {"type": GraphQLWSHandler.GQL_CONNECTION_INIT, "payload": test_payload}
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        assert ws.scope["payload"] == test_payload
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_error_in_custom_websocket_on_connect_is_handled(schema):
    def on_connect(websocket, payload):
        raise ValueError("Oh No!")

    websocket_handler = GraphQLWSHandler(on_connect=on_connect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ERROR
        assert response["payload"] == {"message": "Unexpected error has occurred."}


def test_custom_websocket_connection_error_in_custom_websocket_on_connect_is_handled(
    schema,
):
    def on_connect(websocket, payload):
        raise WebSocketConnectionError({"msg": "Token required", "code": "auth_error"})

    websocket_handler = GraphQLWSHandler(on_connect=on_connect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ERROR
        assert response["payload"] == {"msg": "Token required", "code": "auth_error"}


def test_custom_websocket_on_operation_is_called(schema):
    def on_operation(websocket, operation):
        assert operation.name == "TestOp"
        websocket.scope["on_operation"] = True

    websocket_handler = GraphQLWSHandler(on_operation=on_operation)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "TestOp",
                    "query": "subscription TestOp { ping }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "test1"})
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})
        assert ws.scope["on_operation"] is True


def test_custom_websocket_on_operation_is_awaited_if_its_async(schema):
    async def on_operation(websocket, operation):
        assert operation.name == "TestOp"
        websocket.scope["on_operation"] = True

    websocket_handler = GraphQLWSHandler(on_operation=on_operation)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "TestOp",
                    "query": "subscription TestOp { ping }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "test1"})
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})
        assert ws.scope["on_operation"] is True


def test_error_in_custom_websocket_on_operation_is_handled(schema):
    async def on_operation(websocket, operation):
        raise ValueError("Oh No!")

    websocket_handler = GraphQLWSHandler(on_operation=on_operation)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "TestOp",
                    "query": "subscription TestOp { ping }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "test1"})
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_custom_websocket_on_complete_is_called_on_stop(schema):
    def on_complete(websocket, operation):
        assert operation.name == "TestOp"
        websocket.scope["on_complete"] = True

    websocket_handler = GraphQLWSHandler(on_complete=on_complete)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "TestOp",
                    "query": "subscription TestOp { testSlow }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"testSlow": "slow"}
        assert "on_complete" not in ws.scope
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "test1"})
        assert wait_for_condition(lambda: "on_complete" in ws.scope)
        assert ws.scope["on_complete"] is True


def test_custom_websocket_on_complete_is_called_on_terminate(
    schema,
    timeout=5,
    poll_interval=0.1,
):
    def on_complete(websocket, operation):
        assert operation.name == "TestOp"
        websocket.scope["on_complete"] = True

    websocket_handler = GraphQLWSHandler(on_complete=on_complete)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "TestOp",
                    "query": "subscription TestOp { ping }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})
        condition_met = wait_for_condition(
            lambda: "on_complete" in ws.scope,
            timeout,
            poll_interval,
        )

        assert condition_met and ws.scope.get("on_complete") is True, (
            "on_complete should be set in ws.scope after invalid message"
        )


def test_custom_websocket_on_complete_is_called_on_disconnect(schema):
    def on_complete(websocket, operation):
        assert operation.name == "TestOp"
        websocket.scope["on_complete"] = True

    websocket_handler = GraphQLWSHandler(on_complete=on_complete)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "TestOp",
                    "query": "subscription TestOp { testSlow }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"testSlow": "slow"}
        assert "on_complete" not in ws.scope

    assert ws.scope["on_complete"] is True


def test_custom_websocket_on_complete_is_awaited_if_its_async(
    schema,
    timeout=5,
    poll_interval=0.1,
):
    async def on_complete(websocket, operation):
        assert operation.name == "TestOp"
        websocket.scope["on_complete"] = True

    websocket_handler = GraphQLWSHandler(on_complete=on_complete)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "TestOp",
                    "query": "subscription TestOp { ping }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP})
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})
        condition_met = wait_for_condition(
            lambda: "on_complete" in ws.scope,
            timeout,
            poll_interval,
        )

        assert condition_met and ws.scope.get("on_complete") is True, (
            "on_complete should be set in ws.scope after invalid message"
        )


def test_error_in_custom_websocket_on_complete_is_handled(schema):
    async def on_complete(websocket, operation):
        raise ValueError("Oh No!")

    websocket_handler = GraphQLWSHandler(on_complete=on_complete)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {
                    "operationName": "TestOp",
                    "query": "subscription TestOp { ping }",
                },
            }
        )
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "test1"
        assert response["payload"]["data"] == {"ping": "pong"}
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP})
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_custom_websocket_on_disconnect_is_called_on_terminate_message(
    schema,
    timeout=5,
    poll_interval=0.1,
):
    def on_disconnect(websocket):
        websocket.scope["on_disconnect"] = True

    websocket_handler = GraphQLWSHandler(on_disconnect=on_disconnect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})
        condition_met = wait_for_condition(
            lambda: "on_disconnect" in ws.scope,
            timeout,
            poll_interval,
        )

        assert condition_met and ws.scope.get("on_disconnect") is True, (
            "on_disconnect should be set in ws.scope after invalid message"
        )


def test_custom_websocket_on_disconnect_is_called_on_connection_close(schema):
    def on_disconnect(websocket):
        websocket.scope["on_disconnect"] = True

    websocket_handler = GraphQLWSHandler(on_disconnect=on_disconnect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        assert "on_disconnect" not in ws.scope

    assert ws.scope["on_disconnect"] is True


def test_custom_websocket_on_disconnect_is_awaited_if_its_async(
    schema,
    timeout=5,
    poll_interval=0.1,
):
    async def on_disconnect(websocket):
        websocket.scope["on_disconnect"] = True

    websocket_handler = GraphQLWSHandler(on_disconnect=on_disconnect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})
        condition_met = wait_for_condition(
            lambda: "on_disconnect" in ws.scope,
            timeout,
            poll_interval,
        )

        assert condition_met and ws.scope.get("on_disconnect") is True, (
            "on_disconnect should be set in ws.scope after invalid message"
        )


def test_error_in_custom_websocket_on_disconnect_is_handled(schema):
    async def on_disconnect(websocket):
        raise ValueError("Oh No!")

    websocket_handler = GraphQLWSHandler(on_disconnect=on_disconnect)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_ACK
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_websocket_connection_can_be_kept_alive(
    client_graphql_ws_keepalive,
):
    with client_graphql_ws_keepalive.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.receive_json()
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_CONNECTION_KEEP_ALIVE


def test_connection_not_acknowledged_graphql_ws(client):
    on_connect = Mock()
    client.app.websocket_handler.on_connect = on_connect

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json(
            {
                "type": GraphQLWSHandler.GQL_START,
                "id": "test1",
                "payload": {"query": "subscription { ping }"},
            }
        )

        with pytest.raises(WebSocketDisconnect) as exc_info:
            ws.receive_json()

        assert exc_info.value.code == 4401

    on_connect.assert_not_called()


def test_schema_not_set(client):
    client.app.websocket_handler.schema = None
    with pytest.raises(TypeError):
        with client.websocket_connect("/", ["graphql-ws"]) as ws:
            ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
            ws.send_json(
                {
                    "type": GraphQLWSHandler.GQL_START,
                    "id": "test1",
                    "payload": {"query": "subscription { ping }"},
                }
            )


def test_http_handler_not_set(client):
    client.app.websocket_handler.http_handler = None
    with pytest.raises(TypeError):
        with client.websocket_connect("/", ["graphql-ws"]) as ws:
            ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
            ws.send_json(
                {
                    "type": GraphQLWSHandler.GQL_START,
                    "id": "test2",
                    "payload": {
                        "operationName": None,
                        "query": "query Hello($name: String){ hello(name: $name) }",
                        "variables": {"name": "John"},
                    },
                }
            )


def receive_by_id(ws, count):
    responses = {}
    for _ in range(count):
        response = ws.receive_json()
        responses[response["id"]] = response
    return responses


def start_message(operation_id, query="subscription { testSlow }"):
    return {
        "type": GraphQLWSHandler.GQL_START,
        "id": operation_id,
        "payload": {"query": query},
    }


def test_subscriptions_over_the_limit_are_rejected(schema):
    websocket_handler = GraphQLWSHandler(max_subscriptions_per_connection=2)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.receive_json()
        for operation_id in ("sub1", "sub2", "sub3"):
            ws.send_json(start_message(operation_id))

        responses = receive_by_id(ws, 3)
        assert responses["sub1"]["type"] == GraphQLWSHandler.GQL_DATA
        assert responses["sub2"]["type"] == GraphQLWSHandler.GQL_DATA
        assert responses["sub3"]["type"] == GraphQLWSHandler.GQL_ERROR
        assert responses["sub3"]["payload"]["message"] == SUBSCRIPTIONS_LIMIT_ERROR

        # Queries are not limited
        ws.send_json(start_message("query1", "query { status }"))
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["payload"] == {"data": {"status": True}}

        # Stopping a subscription frees space for new one
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "sub1"})
        ws.send_json(start_message("sub4"))
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "sub4"
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_default_subscriptions_limit_is_100(client):
    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.receive_json()
        for i in range(101):
            ws.send_json(start_message(f"sub{i}"))

        responses = receive_by_id(ws, 101)
        rejected = [
            operation_id
            for operation_id, response in responses.items()
            if response["type"] == GraphQLWSHandler.GQL_ERROR
        ]
        assert rejected == ["sub100"]
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_subscriptions_limit_can_be_disabled(schema):
    websocket_handler = GraphQLWSHandler(max_subscriptions_per_connection=None)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.receive_json()
        for i in range(101):
            ws.send_json(start_message(f"sub{i}"))

        responses = receive_by_id(ws, 101)
        assert all(
            response["type"] == GraphQLWSHandler.GQL_DATA
            for response in responses.values()
        )
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_completed_subscriptions_dont_count_towards_the_limit(schema):
    websocket_handler = GraphQLWSHandler(max_subscriptions_per_connection=1)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.receive_json()
        for operation_id in ("sub1", "sub2", "sub3"):
            ws.send_json(start_message(operation_id, "subscription { ping }"))
            response = ws.receive_json()
            assert response["type"] == GraphQLWSHandler.GQL_DATA
            assert response["id"] == operation_id
            response = ws.receive_json()
            assert response["type"] == GraphQLWSHandler.GQL_COMPLETE
            assert response["id"] == operation_id
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_custom_websocket_on_complete_is_called_when_subscription_completes(schema):
    completed = []

    def on_complete(websocket, operation):
        completed.append(operation.id)

    websocket_handler = GraphQLWSHandler(on_complete=on_complete)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.receive_json()
        ws.send_json(start_message("sub1", "subscription { ping }"))
        ws.receive_json()
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_COMPLETE
        assert wait_for_condition(lambda: completed == ["sub1"])
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})

    assert completed == ["sub1"]


@pytest.fixture
def waiting_schema():
    closed = []

    async def wait_generator(*_):
        try:
            yield {"wait": "ready"}
            await asyncio.sleep(3600)
            yield {"wait": "never"}
        finally:
            closed.append(True)

    subscription = SubscriptionType()
    subscription.set_source("wait", wait_generator)
    schema = make_executable_schema(
        "type Query { _unused: Boolean } type Subscription { wait: String! }",
        subscription,
    )
    return schema, closed


def test_stop_closes_subscription_waiting_for_next_result(waiting_schema):
    schema, closed = waiting_schema
    app = GraphQL(schema, websocket_handler=GraphQLWSHandler())
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.receive_json()
        ws.send_json(start_message("sub1", "subscription { wait }"))
        ws.receive_json()
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "sub1"})
        assert wait_for_condition(lambda: len(closed) == 1)

        # Connection is still usable after stop
        ws.send_json(start_message("sub2", "subscription { wait }"))
        response = ws.receive_json()
        assert response["type"] == GraphQLWSHandler.GQL_DATA
        assert response["id"] == "sub2"
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})


def test_start_with_id_in_use_replaces_previous_subscription(waiting_schema):
    schema, closed = waiting_schema
    websocket_handler = GraphQLWSHandler(max_subscriptions_per_connection=1)
    app = GraphQL(schema, websocket_handler=websocket_handler)
    client = TestClient(app)

    with client.websocket_connect("/", ["graphql-ws"]) as ws:
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_INIT})
        ws.receive_json()
        for _ in range(3):
            ws.send_json(start_message("sub1", "subscription { wait }"))
            response = ws.receive_json()
            assert response["type"] == GraphQLWSHandler.GQL_DATA
            assert response["id"] == "sub1"

        assert wait_for_condition(lambda: len(closed) == 2)
        ws.send_json({"type": GraphQLWSHandler.GQL_STOP, "id": "sub1"})
        assert wait_for_condition(lambda: len(closed) == 3)
        ws.send_json({"type": GraphQLWSHandler.GQL_CONNECTION_TERMINATE})
