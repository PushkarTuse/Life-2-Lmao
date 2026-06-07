from __future__ import annotations

from app.services.taxonomy import get_role_queries


def build_queries(
    *,
    domain: str = "Finance",
    roles: list[str],
    locations: list[str],
    keywords_include: list[str],
    file_path: str | None = None,
) -> dict[str, list[str]]:
    query_map: dict[str, list[str]] = {}
    for row in build_query_rows(
        domain=domain,
        roles=roles,
        locations=locations,
        keywords_include=keywords_include,
        file_path=file_path,
    ):
        input_role = str(row["input_role"])
        query_map.setdefault(input_role, []).append(str(row["generated_query"]))
    return query_map


def build_query_rows(
    *,
    domain: str = "Finance",
    roles: list[str],
    locations: list[str],
    keywords_include: list[str],
    file_path: str | None = None,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for role in roles:
        definitions = get_role_queries(domain, role, file_path=file_path)
        seen_generated_queries: set[str] = set()

        def add_row(*, definition, generated_query: str, variant: str) -> None:
            cleaned_query = generated_query.strip()
            key = cleaned_query.casefold()
            if not cleaned_query or key in seen_generated_queries:
                return
            seen_generated_queries.add(key)
            rows.append(
                {
                    "domain": definition.domain,
                    "input_role": role,
                    "expanded_query": definition.expanded_query,
                    "generated_query": cleaned_query,
                    "category": definition.category,
                    "priority": definition.priority,
                    "tags": "|".join(definition.tags),
                    "variant": variant,
                }
            )

        for definition in definitions:
            add_row(definition=definition, generated_query=definition.expanded_query, variant="base")

        for definition in definitions:
            for location in locations:
                cleaned_location = location.strip()
                if cleaned_location:
                    add_row(
                        definition=definition,
                        generated_query=f"{definition.expanded_query} {cleaned_location}",
                        variant="location",
                    )

        for definition in definitions:
            for keyword in keywords_include:
                cleaned_keyword = keyword.strip()
                if cleaned_keyword:
                    add_row(
                        definition=definition,
                        generated_query=f"{definition.expanded_query} {cleaned_keyword}",
                        variant="keyword",
                    )

    return rows
