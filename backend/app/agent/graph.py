from contextlib import contextmanager

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.engine import make_url

from app.agent import nodes
from app.agent.state import State
from app.core.config import settings


@contextmanager
def checkpoints():
    url = make_url(settings.database_url)
    if url.drivername == "sqlite":
        with SqliteSaver.from_conn_string(url.database + ".checkpoints") as saver:
            saver.setup()
            yield saver
    else:
        from langgraph.checkpoint.postgres import PostgresSaver

        with PostgresSaver.from_conn_string(
            url.set(drivername="postgresql").render_as_string(hide_password=False)
        ) as saver:
            saver.setup()
            yield saver


def workflow(saver):
    graph = StateGraph(State)
    for fn in (
        nodes.load,
        nodes.score,
        nodes.initialize,
        nodes.select_tool,
        nodes.collect,
        nodes.validate,
        nodes.write,
        nodes.pause,
        nodes.finalize,
    ):
        graph.add_node(fn)
    graph.add_edge(START, "load")
    graph.add_edge("load", "score")
    graph.add_edge("score", "initialize")
    graph.add_edge("initialize", "select_tool")
    graph.add_conditional_edges("select_tool", nodes.after_plan, ["collect", "validate"])
    graph.add_conditional_edges("collect", nodes.after_tool, ["select_tool", "validate"])
    graph.add_edge("validate", "write")
    graph.add_edge("write", "pause")
    graph.add_edge("pause", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=saver)


def thread(case_id):
    return {"configurable": {"thread_id": case_id}, "recursion_limit": 40}
