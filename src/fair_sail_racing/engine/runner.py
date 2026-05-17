"""Runs the DAG"""

from fair_sail_racing.pipeline.scratch.artifacts import Input
#from fair_sail_racing.utils import FleetType


def run(target, raw_df):
    """
     BUILDERS = {
    Input: lambda ctx: ctx[Input],
    ScratchValidated: lambda ctx: ScratchValidated(ctx[Input].df),
    ScratchPlaced: lambda ctx: ScratchPlaced(place(ctx[ScratchValidated].df)),
    
    }


    BUILDERS = {
    Input: lambda ctx: ctx[Input],

    ScratchValidated: lambda ctx: ScratchValidated(ctx[Input].df),

    ScratchPlaced: lambda ctx: ScratchPlaced(
        place(ctx[ScratchValidated].df)
    ),

    ScratchScored: lambda ctx: ScratchScored(
        score(ctx[ScratchPlaced].df)
    ),
    }
    
    Usage: result = run(ScratchPlaced, raw_df)
    """
    ctx = {}

    ctx[Input] = Input(raw_df)
    return _build(target, ctx)


def _build(node, ctx):
    if node in ctx:
        return ctx[node]

    # resolve dependencies first
    deps = [_build(dep, ctx) for dep in node.dependencies]

    # construct node from resolved deps
    ctx[node] = node.build(*deps)

    return ctx[node]
