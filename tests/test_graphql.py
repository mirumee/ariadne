import pytest
from graphql import GraphQLError
from graphql.validation.rules import ValidationRule

from ariadne import QueryType, graphql, graphql_sync, make_executable_schema, subscribe
from ariadne.compat import ExecutionContext
from ariadne.types import BaseProxyRootValue


class AlwaysInvalid(ValidationRule):
    def leave_operation_definition(self, *args, **kwargs):
        self.context.report_error(GraphQLError("Invalid"))


class ProxyRootValue(BaseProxyRootValue):
    def update_result(self, result):
        success, data = result
        return success, {"updated": True, **data}


def test_graphql_sync_executes_the_query(schema):
    success, result = graphql_sync(schema, {"query": '{ hello(name: "world") }'})
    assert success
    assert result["data"] == {"hello": "Hello, world!"}


def test_graphql_sync_uses_validation_rules(schema):
    success, result = graphql_sync(
        schema, {"query": '{ hello(name: "world") }'}, validation_rules=[AlwaysInvalid]
    )
    assert not success
    assert result["errors"][0]["message"] == "Invalid"


def test_graphql_sync_uses_execution_context_class(schema):
    class TestExecutionContext(ExecutionContext):
        def execute_field(self, *_):
            return "test"

    success, result = graphql_sync(
        schema,
        {"query": '{ hello(name: "world") }'},
        execution_context_class=TestExecutionContext,
    )
    assert success
    assert result["data"] == {"hello": "test"}


def test_graphql_sync_prevents_introspection_query_when_option_is_disabled(schema):
    success, result = graphql_sync(
        schema, {"query": "{ __schema { types { name } } }"}, introspection=False
    )
    assert not success
    assert (
        result["errors"][0]["message"]
        == "Cannot query '__schema': introspection is disabled."
    )


def test_graphql_sync_executes_the_query_using_result_update_obj(schema):
    success, result = graphql_sync(
        schema,
        {"query": "{ context }"},
        root_value=ProxyRootValue({"context": "Works!"}),
    )
    assert success
    assert result == {
        "data": {"context": "Works!"},
        "updated": True,
    }


@pytest.mark.asyncio
async def test_graphql_executes_the_query(schema):
    success, result = await graphql(schema, {"query": '{ hello(name: "world") }'})
    assert success
    assert result["data"] == {"hello": "Hello, world!"}


@pytest.mark.asyncio
async def test_graphql_uses_validation_rules(schema):
    success, result = await graphql(
        schema, {"query": '{ hello(name: "world") }'}, validation_rules=[AlwaysInvalid]
    )
    assert not success
    assert result["errors"][0]["message"] == "Invalid"


@pytest.mark.asyncio
async def test_graphql_uses_execution_context_class(schema):
    class TestExecutionContext(ExecutionContext):
        def execute_field(self, *_):
            return "test"

    success, result = await graphql(
        schema,
        {"query": '{ hello(name: "world") }'},
        execution_context_class=TestExecutionContext,
    )
    assert success
    assert result["data"] == {"hello": "test"}


@pytest.mark.asyncio
async def test_graphql_prevents_introspection_query_when_option_is_disabled(schema):
    success, result = await graphql(
        schema, {"query": "{ __schema { types { name } } }"}, introspection=False
    )
    assert not success
    assert (
        result["errors"][0]["message"]
        == "Cannot query '__schema': introspection is disabled."
    )


@pytest.mark.asyncio
async def test_graphql_executes_the_query_using_result_update_obj(schema):
    success, result = await graphql(
        schema,
        {"query": "{ context }"},
        root_value=ProxyRootValue({"context": "Works!"}),
    )
    assert success
    assert result == {
        "data": {"context": "Works!"},
        "updated": True,
    }


def test_graphql_sync_returns_true_success_when_execution_produces_errors(schema):
    success, result = graphql_sync(schema, {"query": "{ testError }"})
    assert success
    assert result["data"] is not None
    assert result["errors"]


@pytest.mark.asyncio
async def test_graphql_returns_true_success_when_execution_produces_errors(schema):
    success, result = await graphql(schema, {"query": "{ testError }"})
    assert success
    assert result["data"] is not None
    assert result["errors"]


@pytest.fixture
def non_null_error_schema():
    query = QueryType()

    @query.field("items")
    def resolve_items(*_):
        raise Exception("Test exception")

    @query.field("asyncItems")
    async def resolve_async_items(*_):
        raise Exception("Test exception")

    return make_executable_schema(
        """
        type Query {
            items: [String!]!
            asyncItems: [String!]!
            hello(name: String!): String
        }
        """,
        query,
    )


def test_graphql_sync_returns_true_success_when_non_null_field_error_nulls_data(
    non_null_error_schema,
):
    success, result = graphql_sync(non_null_error_schema, {"query": "{ items }"})
    assert success
    assert result["data"] is None
    assert result["errors"][0]["path"] == ["items"]


@pytest.mark.asyncio
async def test_graphql_returns_true_success_when_non_null_field_error_nulls_data(
    non_null_error_schema,
):
    success, result = await graphql(non_null_error_schema, {"query": "{ asyncItems }"})
    assert success
    assert result["data"] is None
    assert result["errors"][0]["path"] == ["asyncItems"]


variable_query = "query Hello($name: String!) { hello(name: $name) }"


def test_graphql_sync_returns_false_success_for_variable_coercion_error(
    non_null_error_schema,
):
    success, result = graphql_sync(
        non_null_error_schema, {"query": variable_query, "variables": {"name": 1}}
    )
    assert not success
    assert result["errors"]


@pytest.mark.asyncio
async def test_graphql_returns_false_success_for_variable_coercion_error(
    non_null_error_schema,
):
    success, result = await graphql(
        non_null_error_schema, {"query": variable_query, "variables": {}}
    )
    assert not success
    assert result["errors"]


def test_graphql_sync_returns_false_success_for_unknown_operation_name(schema):
    success, result = graphql_sync(
        schema, {"query": "query A { status }", "operationName": "B"}
    )
    assert not success
    assert result["errors"]


@pytest.mark.asyncio
async def test_graphql_returns_false_success_for_missing_operation_name(schema):
    success, result = await graphql(
        schema, {"query": "query A { status } query B { status }"}
    )
    assert not success
    assert result["errors"]


@pytest.mark.asyncio
async def test_subscription_returns_an_async_iterator(schema):
    success, result = await subscribe(schema, {"query": "subscription { ping }"})
    assert success
    # next() doesn't work async and anext is py>=3.10
    response = await result.__anext__()
    assert response.data == {"ping": "pong"}


@pytest.mark.asyncio
async def test_subscription_uses_validation_rules(schema):
    success, result = await subscribe(
        schema, {"query": "subscription { ping }"}, validation_rules=[AlwaysInvalid]
    )
    assert not success
    assert result[0]["message"] == "Invalid"


@pytest.mark.asyncio
async def test_subscription_prevents_introspection_query_when_option_is_disabled(
    schema,
):
    success, result = await subscribe(
        schema, {"query": "{ __schema { types { name } } }"}, introspection=False
    )
    assert not success
    assert result[0]["message"] == "Cannot query '__schema': introspection is disabled."
