function [cls, coeff, offset, rhs_safe, ws, in_safe] = classifyExpression(expr, syms, ctr, inputs, ids, isym)
%CLASSIFYEXPRESSION  S2 for an equation without coefficient fields.
%
%   cls is one of
%     'affine'                 r = 0; exact coefficients from the symbolic
%                              normal form [12.1-L2: "checked symbolically"]
%     'nonlinear'              one lambda factor (mmscore.state.taylorRemainder)
%     'unknown_gain'           a declared input is not in the text (OD2: undefined;
%                              decision OQ-5)
%     'undeclared_input'       the text names an element that is not a declared
%                              input of the relation (the graph would miss it)
%     'unresolved_name'        a token that is neither an element nor a constant
%     'unparseable_expression'
%   Nothing here samples, and nothing is zeroed.
%
%   Element ids in the text (v2 writes e7, e8, ...) are read as the symbols
%   they name. The parser is prepare_expr_eval, the dispatch's own.

    coeff = []; offset = 0; rhs_safe = ''; ws = struct(); in_safe = {};
    % ids -> symbols
    toks = unique(regexp(expr, '(?<![0-9.])[A-Za-z_]\w*', 'match'));
    for t = toks
        j = find(strcmp(ids, t{1}), 1);
        if ~isempty(j) && ~any(strcmp(syms, t{1}))
            expr = regexprep(expr, ['(?<![A-Za-z0-9_])' t{1} '(?![A-Za-z0-9_])'], isym{j});
        end
    end
    try
        prep = prepare_expr_eval(expr, syms, ctr);
    catch ME
        if strcmp(ME.identifier, 'mmscore:expr:unknownName')
            cls = 'unresolved_name'; return;
        end
        rethrow(ME);
    end
    if ~prep.ok, cls = 'unparseable_expression'; return; end
    rhs_safe = prep.rhs_safe; ws = prep.ws;
    in_safe = cellfun(@make_safe_name, syms(inputs), 'UniformOutput', false);
    mentioned = prep.involved_idx;
    if ~all(ismember(inputs, mentioned)), cls = 'unknown_gain'; return; end
    if ~all(ismember(mentioned, inputs)), cls = 'undeclared_input'; return; end

    if ~license('test', 'Symbolic_Toolbox')
        error('mmscore:state:noSymbolic', ...
            'S2 needs the Symbolic Math Toolbox to decide affinity symbolically.');
    end
    % Inputs are renamed to neutral placeholders before str2sym, which would
    % otherwise read names such as i, j, D or E as its own constants/operators.
    rhs_sym = rhs_safe;
    [~, ord] = sort(cellfun(@numel, in_safe), 'descend');
    ph = arrayfun(@(j) sprintf('zzin%dzz', j), 1:numel(in_safe), 'UniformOutput', false);
    for j = ord
        rhs_sym = regexprep(rhs_sym, ['(?<![A-Za-z0-9_])' in_safe{j} '(?![A-Za-z0-9_])'], ph{j});
    end
    % constants that prepare_expr_eval resolves (g, pi) enter as exact values
    cn = setdiff(fieldnames(ws), cellfun(@make_safe_name, syms, 'UniformOutput', false));
    for c = cn(:)'
        if strcmp(c{1}, 'pi_val'), val = 'pi'; else, val = sprintf('(%.17g)', ws.(c{1})); end
        rhs_sym = regexprep(rhs_sym, ['(?<![A-Za-z0-9_])' c{1} '(?![A-Za-z0-9_])'], val);
    end
    ex = str2sym(mmscore.state.rewriteMinMax(rhs_sym));   % min/max via the exact abs identity
    V = sym(ph);
    extra = setdiff(symvar(ex), V);
    if ~isempty(extra), cls = 'unresolved_name'; return; end
    grad = jacobian(ex, V);
    Hs = jacobian(grad, V);
    if all(isAlways(simplify(Hs(:)) == 0, 'Unknown', 'false'))
        cls = 'affine';
        coeff = double(simplify(grad));
        offset = double(simplify(subs(ex, V, zeros(size(V)))));
    else
        cls = 'nonlinear';
    end
end
