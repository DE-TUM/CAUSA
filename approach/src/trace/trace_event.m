function event = trace_event(source_id, target_id, upr_type, F, f, z_ref, step, blocked, induced_by)
% TRACE_EVENT  Constructor for a trace event emitted at each UPR application.
%
% source_id  : string — ID of the source uncertainty element or dimension
% target_id  : string — ID of the target dimension
% upr_type   : string — e.g. 'parametric', 'guarded', 'identity'
% F, f       : affine transformation σ(x) = Fx + f
% z_ref      : zonotope struct with .c and .G of the resulting zonotope
% step       : integer step counter
% blocked   : optional logical flag, true iff scoping blocked the step

    if nargin < 8
        blocked = false;
    end
    if nargin < 9
        induced_by = struct();
    end

    event.source_id   = source_id;
    event.target_id   = target_id;
    event.upr_type    = upr_type;
    event.transform_F = F;
    event.transform_f = f;
    event.z_ref       = z_ref;
    % OD2b B3: the AUTHORITATIVE emptiness label of z_ref -- 'ok' | 'empty' |
    % 'undecided'. The set's geometry is not a reliable carrier (CORA's reduce
    % strips the empty marker to a 0-column row that reads as a point), so a
    % reader of z_ref consults this through zref_usable, never the geometry.
    event.z_ref_status = 'ok';
    event.timestamp   = step;
    event.blocked      = blocked;
    event.block_reason = struct();
    event.induced_by = induced_by;
    % Identity of the relation this edge was induced by. Empty here: the
    % producer fills it in (mmscore.prop.runScenario sets rel.id). Traversal
    % needs it to keep two PARALLEL relations between the same node pair
    % apart, and attribution needs it to tell additive parts of one n-ary
    % relation from separate determinations of the target — see
    % query_backward and SEMANTICS.md §6. Left empty, consumers fall back to
    % per-edge identity, which is correct but not stable across rebuilds.
    event.relation_id = '';
    % The relation's equation text, as authored. The producer fills it in
    % (mmscore.prop.runScenario sets rel.expression). Attribution needs it
    % because the corpus splits ONE n-ary equation across SEVERAL binary
    % relations with distinct ids but the same expression, so the relation id
    % is not the identity of the map — the equation is. See equation_key and
    % SEMANTICS.md §6.
    event.expression = '';
    % What the scoping gate measured for this edge, BOTH readings, recorded
    % whether the edge was admitted or blocked. Producers fill it in from
    % check_allowed's second output; block_reason's g_norm only ever existed
    % on the blocked branch, so an admitted edge previously carried no record
    % of the quantity it was judged on. See scope_magnitude and SEMANTICS.md §7.
    event.scope_magnitude = [];
end
