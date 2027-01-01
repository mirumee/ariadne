import pytest
from graphql import GraphQLSchema, build_schema, default_field_resolver

from ariadne import (
    MutationType,
    ObjectType,
    QueryType,
    SchemaDirectiveVisitor,
    SubscriptionType,
    make_executable_schema,
    validate_root_resolvers_are_set,
)
from ariadne.contrib.federation import make_federated_schema


def dummy_resolver(*_):
    return None  # pragma: no cover


async def dummy_async_source(*_):
    yield None  # pragma: no cover


def dummy_sync_source(*_):
    yield None  # pragma: no cover


def test_validation_passes_when_all_query_resolvers_are_set():
    query = QueryType()
    query.set_field("hello", dummy_resolver)
    query.set_field("world", dummy_resolver)

    schema = make_executable_schema(
        """
        type Query {
            hello: String
            world: String
        }
        """,
        query,
    )

    validate_root_resolvers_are_set(schema)


def test_validation_passes_when_query_mutation_and_subscription_are_set():
    query = QueryType()
    query.set_field("hello", dummy_resolver)

    mutation = MutationType()
    mutation.set_field("update", dummy_resolver)

    subscription = SubscriptionType()
    subscription.set_source("events", dummy_async_source)

    schema = make_executable_schema(
        """
        type Query {
            hello: String
        }

        type Mutation {
            update: Boolean
        }

        type Subscription {
            events: String
        }
        """,
        query,
        mutation,
        subscription,
    )

    validate_root_resolvers_are_set(schema)


def test_validation_passes_for_sync_generator_subscription_source():
    query = QueryType()
    query.set_field("hello", dummy_resolver)

    subscription = SubscriptionType()
    subscription.set_source("counter", dummy_sync_source)

    schema = make_executable_schema(
        """
        type Query {
            hello: String
        }

        type Subscription {
            counter: Int
        }
        """,
        query,
        subscription,
    )

    validate_root_resolvers_are_set(schema)


def test_validation_passes_for_non_root_types_using_default_resolvers():
    query = QueryType()
    query.set_field("user", dummy_resolver)

    schema = make_executable_schema(
        """
        type Query {
            user: User
        }

        type User {
            id: ID!
            firstName: String!
        }
        """,
        query,
        convert_names_case=True,
    )

    validate_root_resolvers_are_set(schema)


def test_validation_raises_for_missing_query_resolver():
    schema = make_executable_schema(
        """
        type Query {
            hello: String
        }
        """
    )

    with pytest.raises(
        ValueError,
        match=r"^Root resolvers are not set for the following fields: Query\.hello$",
    ):
        validate_root_resolvers_are_set(schema)


def test_validation_raises_for_missing_mutation_resolver():
    query = QueryType()
    query.set_field("hello", dummy_resolver)

    schema = make_executable_schema(
        """
        type Query {
            hello: String
        }

        type Mutation {
            createUser: Boolean
        }
        """,
        query,
    )

    with pytest.raises(
        ValueError,
        match=(
            r"^Root resolvers are not set for the following fields: "
            r"Mutation\.createUser$"
        ),
    ):
        validate_root_resolvers_are_set(schema)


def test_validation_raises_for_missing_subscription_source():
    query = QueryType()
    query.set_field("hello", dummy_resolver)

    schema = make_executable_schema(
        """
        type Query {
            hello: String
        }

        type Subscription {
            messages: String
        }
        """,
        query,
    )

    with pytest.raises(
        ValueError,
        match=(
            r"^Root resolvers are not set for the following fields: "
            r"Subscription\.messages$"
        ),
    ):
        validate_root_resolvers_are_set(schema)


def test_validation_raises_when_subscription_has_only_field_resolver_and_no_source():
    query = QueryType()
    query.set_field("hello", dummy_resolver)

    subscription = SubscriptionType()
    subscription.set_field("messages", dummy_resolver)

    schema = make_executable_schema(
        """
        type Query {
            hello: String
        }

        type Subscription {
            messages: String
        }
        """,
        query,
        subscription,
    )

    with pytest.raises(
        ValueError,
        match=(
            r"^Root resolvers are not set for the following fields: "
            r"Subscription\.messages$"
        ),
    ):
        validate_root_resolvers_are_set(schema)


def test_validation_reports_all_missing_root_resolvers_across_root_types():
    query = QueryType()
    query.set_field("ok", dummy_resolver)

    schema = make_executable_schema(
        """
        type Query {
            ok: String
            missingA: String
            missingB: String
        }

        type Mutation {
            missingMutation: Boolean
        }

        type Subscription {
            missingSubscription: String
        }
        """,
        query,
    )

    with pytest.raises(
        ValueError,
        match=(
            r"^Root resolvers are not set for the following fields: "
            r"Query\.missingA, Query\.missingB, "
            r"Mutation\.missingMutation, Subscription\.missingSubscription$"
        ),
    ):
        validate_root_resolvers_are_set(schema)


def test_validation_catches_missing_root_resolver_with_convert_names_case():
    schema = make_executable_schema(
        """
        type Query {
            helloWorld: String
        }

        type Mutation {
            createUser: Boolean
        }
        """,
        convert_names_case=True,
    )

    with pytest.raises(
        ValueError,
        match=(
            r"^Root resolvers are not set for the following fields: "
            r"Query\.helloWorld, Mutation\.createUser$"
        ),
    ):
        validate_root_resolvers_are_set(schema)


def test_validation_catches_explicit_default_field_resolver():
    query = QueryType()
    query.set_field("hello", default_field_resolver)

    schema = make_executable_schema(
        """
        type Query {
            hello: String
        }
        """,
        query,
    )

    with pytest.raises(
        ValueError,
        match=r"^Root resolvers are not set for the following fields: Query\.hello$",
    ):
        validate_root_resolvers_are_set(schema)


def test_validation_supports_custom_root_operation_type_names():
    schema = build_schema(
        """
        schema {
            query: RootQuery
            mutation: RootMutation
            subscription: RootSubscription
        }

        type RootQuery {
            ping: String
        }

        type RootMutation {
            reset: Boolean
        }

        type RootSubscription {
            updates: String
        }
        """
    )

    with pytest.raises(
        ValueError,
        match=(
            r"^Root resolvers are not set for the following fields: "
            r"RootQuery\.ping, RootMutation\.reset, RootSubscription\.updates$"
        ),
    ):
        validate_root_resolvers_are_set(schema)

    root_query = ObjectType("RootQuery")
    root_query.set_field("ping", dummy_resolver)
    root_query.bind_to_schema(schema)

    root_mutation = ObjectType("RootMutation")
    root_mutation.set_field("reset", dummy_resolver)
    root_mutation.bind_to_schema(schema)

    assert schema.subscription_type is not None
    schema.subscription_type.fields["updates"].subscribe = dummy_async_source

    validate_root_resolvers_are_set(schema)


def test_validation_passes_when_directive_sets_root_resolver():
    class CustomResolverDirective(SchemaDirectiveVisitor):
        def visit_field_definition(self, field, object_type):
            field.resolve = dummy_resolver
            return field

    schema = make_executable_schema(
        """
        directive @custom on FIELD_DEFINITION

        type Query {
            hello: String @custom
        }
        """,
        directives={"custom": CustomResolverDirective},
    )

    validate_root_resolvers_are_set(schema)


def test_validation_works_with_federated_schema():
    query = QueryType()
    query.set_field("hello", dummy_resolver)

    schema = make_federated_schema(
        """
        type Query {
            hello: String
        }
        """,
        query,
    )

    validate_root_resolvers_are_set(schema)

    schema_missing = make_federated_schema(
        """
        type Query {
            hello: String
        }
        """
    )

    with pytest.raises(
        ValueError,
        match=r"^Root resolvers are not set for the following fields: Query\.hello$",
    ):
        validate_root_resolvers_are_set(schema_missing)


def test_validation_handles_empty_schema_without_root_types():
    schema = GraphQLSchema()
    validate_root_resolvers_are_set(schema)
