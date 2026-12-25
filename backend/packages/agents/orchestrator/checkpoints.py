from base64 import b64decode, b64encode

from langgraph.checkpoint.memory import InMemorySaver


def restore(config, saved):
    memory = InMemorySaver()
    if saved:
        kind, encoded = saved
        cp, metadata = memory.serde.loads_typed((kind, b64decode(encoded)))
        memory.put(config, cp, metadata, cp["channel_versions"])
    return memory


def persist(memory, config):
    record = memory.get_tuple(config)
    kind, blob = memory.serde.dumps_typed([record.checkpoint, record.metadata])
    return [kind, b64encode(blob).decode()]
