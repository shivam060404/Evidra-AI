from base64 import b64decode, b64encode

from langgraph.checkpoint.memory import InMemorySaver


def restore(config, saved, scope):
    memory = InMemorySaver()
    if saved:
        if isinstance(saved, dict):
            if any(
                saved.get(k) != v
                for k, v in dict(scope, graph_version=1, serializer_version=1).items()
            ):
                raise ValueError("Incompatible checkpoint. Staff review required.")
            saved = saved["payload"]
        kind, encoded = saved
        cp, metadata = memory.serde.loads_typed((kind, b64decode(encoded)))
        memory.put(config, cp, metadata, cp["channel_versions"])
    return memory


def persist(memory, config, scope, cursor, job):
    record = memory.get_tuple(config)
    kind, blob = memory.serde.dumps_typed([record.checkpoint, record.metadata])
    return dict(
        scope,
        graph_version=1,
        serializer_version=1,
        cursor=cursor,
        accepted=[job] if job else [],
        payload=[kind, b64encode(blob).decode()],
    )
