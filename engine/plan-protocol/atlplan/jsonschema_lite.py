"""A small JSON Schema (2020-12 subset) validator, stdlib only.

Supported keywords: type, const, enum, minimum, maximum, exclusiveMinimum, exclusiveMaximum, minLength,
maxLength, pattern, required, properties, additionalProperties (bool or schema), propertyNames, minProperties,
maxProperties, items (single schema), minItems, maxItems, uniqueItems, oneOf, $ref (local '#/$defs/..').
Annotation keywords (title, description, default, examples, $comment, $schema, $id, $defs) are ignored.
Any other keyword raises SchemaError, so a schema can never silently lose a constraint.

errors = validate(instance, schema) -> list of (json_pointer_path, message)
"""
import json
import re

ANNOTATIONS = {"title", "description", "default", "examples", "$comment", "$schema", "$id", "$defs"}
KNOWN = {
    "type", "const", "enum", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "minLength",
    "maxLength", "pattern", "required", "properties", "additionalProperties", "propertyNames",
    "minProperties", "maxProperties", "items", "minItems", "maxItems", "uniqueItems", "oneOf", "$ref",
}


class SchemaError(Exception):
    pass


def _is(inst, t):
    if t == "object":
        return isinstance(inst, dict)
    if t == "array":
        return isinstance(inst, list)
    if t == "string":
        return isinstance(inst, str)
    if t == "boolean":
        return isinstance(inst, bool)
    if t == "null":
        return inst is None
    if t == "integer":
        return isinstance(inst, int) and not isinstance(inst, bool)
    if t == "number":
        return isinstance(inst, (int, float)) and not isinstance(inst, bool)
    raise SchemaError("unknown type " + repr(t))


def _tname(inst):
    if inst is None:
        return "null"
    for t in ("boolean", "integer", "number", "string", "array", "object"):
        if _is(inst, t):
            return t
    return type(inst).__name__


def _resolve(schema, root):
    while "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/$defs/"):
            raise SchemaError("unsupported $ref " + ref)
        target = root.get("$defs", {}).get(ref[len("#/$defs/"):])
        if target is None:
            raise SchemaError("dangling $ref " + ref)
        extra = {k: v for k, v in schema.items() if k != "$ref"}
        schema = dict(target, **extra) if extra else target
    return schema


def _eq(a, b):
    # JSON equality without bool/int confusion
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    return a == b


def _candidate(branch, inst):
    """Is this oneOf branch the one the author most likely meant? Used only to pick which errors to show."""
    props = branch.get("properties", {})
    disc = {k: v for k, v in props.items() if "const" in v or "enum" in v}
    if disc:
        if not isinstance(inst, dict):
            return False
        for k, v in disc.items():
            if k not in inst:
                return False
            if "const" in v and not _eq(inst[k], v["const"]):
                return False
            if "enum" in v and not any(_eq(inst[k], e) for e in v["enum"]):
                return False
        return True
    return isinstance(inst, dict) and any(k in inst for k in branch.get("required", []))


def _v(inst, schema, root, path, errors):
    schema = _resolve(schema, root)
    for k in schema:
        if k not in KNOWN and k not in ANNOTATIONS:
            raise SchemaError("unsupported keyword " + repr(k))
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is(inst, t) for t in types):
            errors.append((path, "expected %s, got %s" % (" or ".join(types), _tname(inst))))
            return
    if "const" in schema and not _eq(inst, schema["const"]):
        errors.append((path, "must be %s" % json.dumps(schema["const"])))
    if "enum" in schema and not any(_eq(inst, e) for e in schema["enum"]):
        errors.append((path, "must be one of %s" % ", ".join(json.dumps(e) for e in schema["enum"])))
    if _is(inst, "number") if not isinstance(inst, bool) else False:
        if "minimum" in schema and inst < schema["minimum"]:
            errors.append((path, "must be >= %s" % schema["minimum"]))
        if "maximum" in schema and inst > schema["maximum"]:
            errors.append((path, "must be <= %s" % schema["maximum"]))
        if "exclusiveMinimum" in schema and inst <= schema["exclusiveMinimum"]:
            errors.append((path, "must be > %s" % schema["exclusiveMinimum"]))
        if "exclusiveMaximum" in schema and inst >= schema["exclusiveMaximum"]:
            errors.append((path, "must be < %s" % schema["exclusiveMaximum"]))
    if isinstance(inst, str):
        if "minLength" in schema and len(inst) < schema["minLength"]:
            errors.append((path, "must be at least %d characters" % schema["minLength"]))
        if "maxLength" in schema and len(inst) > schema["maxLength"]:
            errors.append((path, "must be at most %d characters" % schema["maxLength"]))
        if "pattern" in schema and not re.search(schema["pattern"], inst):
            errors.append((path, "does not match pattern %s" % schema["pattern"]))
    if isinstance(inst, dict):
        for r in schema.get("required", []):
            if r not in inst:
                errors.append((path, "missing required property '%s'" % r))
        if "minProperties" in schema and len(inst) < schema["minProperties"]:
            errors.append((path, "must have at least %d properties" % schema["minProperties"]))
        if "maxProperties" in schema and len(inst) > schema["maxProperties"]:
            errors.append((path, "must have at most %d properties" % schema["maxProperties"]))
        props = schema.get("properties", {})
        for k, val in inst.items():
            sub = path + "/" + k
            if "propertyNames" in schema:
                kerrs = []
                _v(k, schema["propertyNames"], root, sub, kerrs)
                errors.extend((sub, "property name: " + m) for _, m in kerrs)
            if k in props:
                _v(val, props[k], root, sub, errors)
            elif "additionalProperties" in schema:
                ap = schema["additionalProperties"]
                if ap is False:
                    errors.append((sub, "unknown property '%s'" % k))
                elif ap is not True:
                    _v(val, ap, root, sub, errors)
    if isinstance(inst, list):
        if "minItems" in schema and len(inst) < schema["minItems"]:
            errors.append((path, "must have at least %d items" % schema["minItems"]))
        if "maxItems" in schema and len(inst) > schema["maxItems"]:
            errors.append((path, "must have at most %d items" % schema["maxItems"]))
        if schema.get("uniqueItems"):
            seen = []
            for i, it in enumerate(inst):
                if any(_eq(it, s) for s in seen):
                    errors.append((path + "/" + str(i), "duplicate item %s" % json.dumps(it)))
                seen.append(it)
        if "items" in schema:
            for i, it in enumerate(inst):
                _v(it, schema["items"], root, path + "/" + str(i), errors)
    if "oneOf" in schema:
        results = []
        for br in schema["oneOf"]:
            errs = []
            _v(inst, br, root, path, errs)
            results.append(errs)
        passing = [i for i, e in enumerate(results) if not e]
        if len(passing) > 1:
            errors.append((path, "matches more than one allowed form"))
        elif not passing:
            cands = [i for i, br in enumerate(schema["oneOf"]) if _candidate(_resolve(br, root), inst)]
            if cands:
                for i in cands:
                    errors.extend(results[i])
            else:
                forms = "; ".join(_resolve(b, root).get("title", "?") for b in schema["oneOf"])
                errors.append((path, "does not match any allowed form (%s)" % forms))


def validate(instance, schema):
    errors = []
    _v(instance, schema, schema, "", errors)
    return errors


class DuplicateKeyError(ValueError):
    pass


def _pairs(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise DuplicateKeyError("duplicate key %r" % k)
        d[k] = v
    return d


def _const(name):
    raise ValueError("invalid JSON constant " + name)


def loads_strict(text):
    """json.loads that rejects duplicate keys and NaN/Infinity (an LLM may emit them; last-one-wins is a silent bug)."""
    return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const)
