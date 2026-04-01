"""
OpenAPI JSON to Compact YAML Converter
=======================================

Converts OpenAPI 3.x JSON files into the compact plain-text YAML notation
used throughout the book. This is NOT standard YAML -- it is a simplified
notation designed for minimal token usage when fed to language models.

Usage:
    python openapi_to_yaml.py input.json output.yaml
    python openapi_to_yaml.py eventforge_openapi.json eventforge_yaml.yaml
    python openapi_to_yaml.py --help
"""

import json
import sys
import argparse
from pathlib import Path


def resolve_ref(ref_path, root):
    """Resolve a $ref pointer within the document.

    Handles JSON Pointer strings like '#/components/schemas/Event'.
    Returns the resolved object or None if the path is invalid.
    """
    if not ref_path.startswith("#/"):
        return None
    parts = ref_path[2:].split("/")
    node = root
    for part in parts:
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return None
    return node


def resolve_schema(schema, root, depth=0, max_depth=10):
    """Recursively resolve $ref references in a schema object.

    Returns a new dict with all $ref pointers replaced by their targets.
    Includes a depth guard to prevent infinite recursion on circular refs.
    """
    if schema is None or depth > max_depth:
        return schema

    if "$ref" in schema:
        resolved = resolve_ref(schema["$ref"], root)
        if resolved is not None:
            return resolve_schema(resolved, root, depth + 1, max_depth)
        return schema

    result = {}
    for key, value in schema.items():
        if isinstance(value, dict):
            result[key] = resolve_schema(value, root, depth + 1, max_depth)
        elif isinstance(value, list):
            result[key] = [
                resolve_schema(item, root, depth + 1, max_depth)
                if isinstance(item, dict)
                else item
                for item in value
            ]
        else:
            result[key] = value
    return result


def format_schema_properties(schema, root, indent=4):
    """Flatten a schema's properties into indented plain-text lines."""
    lines = []
    if not isinstance(schema, dict):
        return lines

    schema = resolve_schema(schema, root)
    required_fields = set(schema.get("required", []))
    properties = schema.get("properties", {})

    for prop_name, prop_def in properties.items():
        prop_def = resolve_schema(prop_def, root)
        prop_type = prop_def.get("type", "")
        description = prop_def.get("description", "")
        enum_values = prop_def.get("enum")
        is_required = prop_name in required_fields

        # Build qualifier string
        qualifiers = []
        if is_required:
            qualifiers.append("required")
        if prop_type == "object":
            qualifiers.append("object")
        elif prop_type == "array":
            items = prop_def.get("items", {})
            items = resolve_schema(items, root)
            if items.get("type") == "object":
                qualifiers.append("array of objects")
            else:
                qualifiers.append("array")
        elif prop_type == "integer":
            qualifiers.append("int")

        qualifier_str = f" ({', '.join(qualifiers)})" if qualifiers else ""

        # Value description
        if enum_values:
            value_str = "|".join(str(v) for v in enum_values)
        elif description:
            value_str = description
        else:
            value_str = prop_type

        prefix = " " * indent
        lines.append(f"{prefix}{prop_name}{qualifier_str}: {value_str}")

        # Recurse into nested objects
        if prop_type == "object" and "properties" in prop_def:
            nested = format_schema_properties(prop_def, root, indent + 2)
            lines.extend(nested)

        # Recurse into array item objects
        if prop_type == "array":
            items = resolve_schema(prop_def.get("items", {}), root)
            if isinstance(items, dict) and items.get("type") == "object":
                nested = format_schema_properties(items, root, indent + 2)
                lines.extend(nested)

    return lines


def format_response_schema(schema, root):
    """Summarize a response schema into a compact description string."""
    schema = resolve_schema(schema, root)
    if not isinstance(schema, dict):
        return ""

    schema_type = schema.get("type", "")

    if schema_type == "array":
        items = resolve_schema(schema.get("items", {}), root)
        if items.get("type") == "object":
            props = list(items.get("properties", {}).keys())
            if props:
                return f"Returns array of objects with {', '.join(props)}"
        return "Returns array"

    if schema_type == "object":
        properties = schema.get("properties", {})
        # Check if this is a wrapper with nested structures
        simple_props = []
        nested_parts = []
        for pname, pdef in properties.items():
            pdef = resolve_schema(pdef, root)
            ptype = pdef.get("type", "")
            if ptype in ("object", "array"):
                nested_props = []
                if ptype == "object" and "properties" in pdef:
                    nested_props = list(pdef["properties"].keys())
                elif ptype == "array":
                    items = resolve_schema(pdef.get("items", {}), root)
                    if isinstance(items, dict) and "properties" in items:
                        nested_props = list(items["properties"].keys())
                if nested_props:
                    nested_parts.append(f"{pname}: {{ {', '.join(nested_props)} }}")
                else:
                    simple_props.append(pname)
            else:
                simple_props.append(pname)

        parts = simple_props + nested_parts
        if parts:
            return f"Returns {', '.join(parts)}"

    return ""


def extract_operation_name(method, path, operation):
    """Derive a readable operation name from the OpenAPI operation."""
    op_id = operation.get("operationId")
    if op_id:
        # Convert camelCase to snake_case
        name = ""
        for ch in op_id:
            if ch.isupper() and name:
                name += "_" + ch.lower()
            else:
                name += ch.lower()
        return name

    # Fallback: derive from method + path
    segments = [s for s in path.strip("/").split("/") if not s.startswith("{")]
    return f"{method}_{'_'.join(segments)}"


def convert_openapi_to_yaml(openapi_doc):
    """Convert a parsed OpenAPI document to compact YAML notation.

    Returns the formatted string.
    """
    lines = []

    # Header
    info = openapi_doc.get("info", {})
    title = info.get("title", "API")
    version = info.get("version", "1.0")
    lines.append(f"{title} v{version}")
    lines.append("")

    # Base URL
    servers = openapi_doc.get("servers", [])
    if servers:
        lines.append(f"base_url: {servers[0].get('url', '')}")

    # Authentication
    components = openapi_doc.get("components", {})
    security_schemes = components.get("securitySchemes", {})
    if security_schemes:
        lines.append("authentication:")
        for scheme_name, scheme_def in security_schemes.items():
            scheme_type = scheme_def.get("scheme", scheme_def.get("type", ""))
            desc = scheme_def.get("description", "")
            if scheme_type == "bearer":
                lines.append("  api_requests: Bearer token in Authorization header")
            elif desc:
                lines.append(f"  {scheme_name}: {desc}")
            else:
                lines.append(f"  {scheme_name}: {scheme_type}")
    lines.append("")

    # Paths
    paths = openapi_doc.get("paths", {})
    for path, path_item in paths.items():
        for method in ("get", "post", "put", "patch", "delete"):
            if method not in path_item:
                continue

            operation = path_item[method]
            op_name = extract_operation_name(method, path, operation)

            lines.append(f"{op_name}:")
            lines.append(f"  {method.upper()} {path}")

            # Collect parameters by location
            params = operation.get("parameters", [])
            header_params = []
            path_params = []
            query_params = []

            for param in params:
                param = resolve_schema(param, openapi_doc)
                location = param.get("in", "query")
                name = param.get("name", "")
                required = param.get("required", False)
                description = param.get("description", "")
                schema = resolve_schema(param.get("schema", {}), openapi_doc)

                qualifiers = []
                if location == "path":
                    qualifiers.append("path")
                    qualifiers.append("required")
                elif location == "query":
                    qualifiers.append("query")
                elif location == "header":
                    pass  # headers handled separately

                if required and "required" not in qualifiers:
                    qualifiers.append("required")

                ptype = schema.get("type", "")
                if ptype == "integer":
                    qualifiers.append("int")

                enum_values = schema.get("enum")
                if enum_values:
                    value_str = "|".join(str(v) for v in enum_values)
                elif description:
                    value_str = description
                else:
                    value_str = ptype or name

                qualifier_str = f" ({', '.join(qualifiers)})" if qualifiers else ""

                if location == "header":
                    opt_str = "optional" if not required else "required"
                    header_params.append(f"    {name} ({opt_str}): {description or name}")
                elif location == "path":
                    path_params.append(
                        f"    {name}{qualifier_str}: {value_str}"
                    )
                else:
                    query_params.append(
                        f"    {name}{qualifier_str}: {value_str}"
                    )

            # Header parameters
            if header_params:
                lines.append("  headers:")
                lines.extend(header_params)

            # Body parameters
            request_body = operation.get("requestBody", {})
            body_content = request_body.get("content", {})
            json_body = body_content.get("application/json", {})
            body_schema = json_body.get("schema", {})
            body_schema = resolve_schema(body_schema, openapi_doc)

            body_lines = []
            if body_schema and body_schema.get("properties"):
                body_lines = format_schema_properties(body_schema, openapi_doc, indent=4)

            all_param_lines = path_params + query_params + body_lines
            if all_param_lines:
                lines.append("  parameters:")
                lines.extend(all_param_lines)

            # Responses
            responses = operation.get("responses", {})
            if responses:
                lines.append("  responses:")
                for status_code, resp_def in sorted(responses.items()):
                    resp_def = resolve_schema(resp_def, openapi_doc)
                    description = resp_def.get("description", "")

                    # Try to get a schema summary for success responses
                    resp_content = resp_def.get("content", {})
                    resp_json = resp_content.get("application/json", {})
                    resp_schema = resp_json.get("schema", {})

                    if resp_schema:
                        schema_summary = format_response_schema(resp_schema, openapi_doc)
                        if schema_summary:
                            lines.append(f"    {status_code}: {schema_summary}")
                            continue

                    # Fallback to description
                    short_desc = description.split(" - ")[-1] if " - " in description else description
                    lines.append(f"    {status_code}: {short_desc}")

            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(
        description="Convert OpenAPI JSON to compact YAML plain-text notation.",
        epilog="Example: python openapi_to_yaml.py eventforge_openapi.json eventforge_yaml.yaml",
    )
    parser.add_argument(
        "input",
        help="Path to the OpenAPI JSON file",
    )
    parser.add_argument(
        "output",
        help="Path for the output YAML plain-text file",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress informational output",
    )

    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        print(f"Error: input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(input_path) as f:
            openapi_doc = json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: invalid JSON in {input_path}: {e}", file=sys.stderr)
        sys.exit(1)

    yaml_text = convert_openapi_to_yaml(openapi_doc)

    with open(output_path, "w") as f:
        f.write(yaml_text)

    if not args.quiet:
        info = openapi_doc.get("info", {})
        paths_count = len(openapi_doc.get("paths", {}))
        print(f"Converted: {info.get('title', 'API')} v{info.get('version', '?')}")
        print(f"  Paths: {paths_count}")
        print(f"  Output: {output_path}")
        print(f"  Size: {len(yaml_text)} characters")


if __name__ == "__main__":
    main()
