# CHANGELOG

All notable unreleased changes to this project will be documented in this file.

For released versions, see the [Releases](https://github.com/mirumee/ariadne/releases) page.

## Unreleased

### Security

- Limit the number of subscriptions active at the same time on a single websocket connection in `GraphQLTransportWSHandler` and `GraphQLWSHandler`. The default limit is `100` and can be changed with the new `max_subscriptions_per_connection` option (`None` disables it). Subscriptions over the limit are rejected with an `error` message for that operation.
- `GraphQLWSHandler`: starting an operation with an ID that is already in use now stops the previous operation instead of leaving it running with no way to stop it.
- `GraphQLWSHandler`: stopping a subscription that is waiting for its next result no longer fails with `RuntimeError: aclose(): asynchronous generator is already running`. Active subscriptions are now closed correctly when the client stops them or disconnects.

### Changed

- `graphql` and `graphql_sync` now return `True` as the first item of the result tuple whenever the operation was executed, including when an error in a non-null field propagated up and set `data` to `null`. Previously `success` was `False` in that case, so the ASGI and WSGI apps, and integrations that map `success` to the HTTP status (`200 if success else 400`), returned `400 Bad Request` even though the resolvers ran. Those responses now use `200 OK`, as the GraphQL-over-HTTP specification recommends for execution errors. Requests rejected before execution still return `False` and `400`: invalid request data, syntax errors, validation errors, a missing or unknown operation, and variables that can't be coerced. The response body is unchanged.
- `GraphQLWSHandler`: subscriptions that complete on their own are removed from the connection's active operations, and `on_complete` is called for them right away instead of when the client disconnects.
- `Operation` dataclass has a new optional `task` field with the `asyncio.Task` sending the operation's results.

### Fixed

- Enum values passed in variables no longer fail with `TypeError: patched_parse_value() takes 1 positional argument but 2 were given` on graphql-core 3.2.14 and later.


### Fixed

- Fixed `convert_camel_case_to_snake` adding an extra underscore after an existing one (eg. `snake_Case` became `snake__case`) and splitting acronyms followed by digits (eg. `HTTP2Server` became `htt_p_2_server` instead of `http_2_server`).
