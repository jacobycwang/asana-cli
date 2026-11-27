# Asana REST notes for `asana`

Hand-maintained notes on the Asana REST API (https://app.asana.com/api/1.0).
Coding agents read them with `asana docs TOPIC` or `asana docs search QUERY` (offline).
Topics: auth, subtasks, quirks.
Call the API only through `asana api METHOD PATH` or the task/subtask commands; never curl.
The token comes from `ASANA_ACCESS_TOKEN` only. It never appears in argv, output or files.
Official reference: https://developers.asana.com/reference/rest-api-reference
