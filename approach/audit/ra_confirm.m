function R = ra_confirm(R, A, defrec)
%RA_CONFIRM  Post-propagation confirmation gate for reported redundancies.
%   Supersedes the P-A1 conditional_on_definedness flag as the reported
%   redundancy status (the flag stays in the data for traceability).
%
%   Runs on EVERY reported redundancy -- decision 'redundant' or 'vacuous', and
%   every member of an equivalence class -- whatever the P-A1 flag says. It is
%   confirmed only if every quantity referenced by the rule AND by the rules
%   that imply it is DEFINED after propagation:
%     vacuous             the rule itself (implied by the facts alone)
%     redundant           the rule and every other defined rule of its group
%                         (the audit decides redundancy against the rest of
%                         the group, so they are its premises)
%     equivalence member  the rule and every member of its class
%   Referenced quantities: r_e for an arriving (arr) atom, rho_e for a retained
%   (ret) atom, a_e(s) for every source s named by a src atom.
%   Definedness comes from DEFREC (ra_defrec_export: already computed values,
%   no LP). An element with a defined r_e that does not list s has a_e(s) = 0,
%   defined (s does not reach e). Contradictions are not touched.
%
%   Adds to every row: confirmation ('confirmed' | 'unconfirmed' | '' when no
%   redundancy is reported) and confirmation_undefined ('qty(element[,src]):
%   reason; ...').
    rows = R.rules;
    for i = 1:numel(rows)
        rows(i).confirmation = '';
        rows(i).confirmation_undefined = '';
    end
    if isempty(defrec), R.rules = rows; return; end
    rulesById = containers.Map();
    for i = 1:numel(A.rules), rulesById(A.rules(i).id) = A.rules(i); end
    for i = 1:numel(rows)
        isRed = any(strcmp(rows(i).decision, {'redundant', 'vacuous'})) || ~isempty(rows(i).equivalence_class);
        if ~isRed || ~strcmp(rows(i).status, 'defined'), continue; end
        ids = {rows(i).rule_id};
        if strcmp(rows(i).decision, 'redundant')
            same = strcmp({rows.group}, rows(i).group) & strcmp({rows.status}, 'defined');
            ids = [ids, {rows(same).rule_id}]; %#ok<AGROW>
        end
        if ~isempty(rows(i).equivalence_class)
            cls = regexp(strtrim(strrep(strrep(rows(i).equivalence_class, '{', ''), '}', '')), '\s+', 'split');
            ids = [ids, cls]; %#ok<AGROW>
        end
        ids = unique(ids);
        und = {};
        for k = 1:numel(ids)
            if ~isKey(rulesById, ids{k}), continue; end
            q = rulesById(ids{k});
            Q = qset(q.phi, q.element, {});
            for m = 1:numel(Q)
                r = undefined_reason(defrec, Q{m});
                if ~isempty(r), und{end + 1} = sprintf('%s: %s', qlabel(Q{m}), r); end %#ok<AGROW>
            end
        end
        und = unique(und);
        if isempty(und)
            rows(i).confirmation = 'confirmed';
        else
            rows(i).confirmation = 'unconfirmed';
            rows(i).confirmation_undefined = strjoin(und, '; ');
        end
    end
    R.rules = rows;
end

function Q = qset(phi, e, Q)
%QSET  The quantities a rule formula references: {kind, element, source}.
    if isstruct(phi) && numel(phi) > 1, phi = num2cell(phi); end
    if iscell(phi)
        for i = 1:numel(phi), Q = qset(phi{i}, e, Q); end
        return;
    end
    switch phi.op
        case {'mag', 'nondeg'}
            if strcmp(phi.k, 'arr'), Q{end + 1} = {'r_e', e, ''};
            else,                    Q{end + 1} = {'rho', e, ''}; end
        case 'src'
            it = phi.eps; if isstruct(it), it = num2cell(it); end
            for i = 1:numel(it), Q{end + 1} = {'a_e', e, it{i}.source}; end %#ok<AGROW>
        otherwise
            args = {};
            if isfield(phi, 'args'), args = phi.args; elseif isfield(phi, 'arg'), args = {phi.arg}; end
            Q = qset(args, e, Q);
    end
end

function s = qlabel(q)
    if isempty(q{3}), s = sprintf('%s(%s)', q{1}, q{2});
    else, s = sprintf('%s(%s,%s)', q{1}, q{2}, q{3}); end
end

function r = undefined_reason(defrec, q)
%UNDEFINED_REASON  '' if the quantity is defined after propagation, else the code.
    E = defrec.elements; en = matlab.lang.makeValidName(q{2});
    if ~isfield(E, en), r = 'not_a_symbol'; return; end
    x = E.(en);
    switch q{1}
        case 'r_e'
            r = ''; if isempty(x.r_e), r = x.r_reason; end
        case 'rho'
            r = ''; if isempty(x.rho), r = x.rho_reason; end
        case 'a_e'
            if isempty(x.r_e), r = x.r_reason; return; end        % no image at all
            sn = matlab.lang.makeValidName(q{3});
            if isstruct(x.a) && isfield(x.a, sn)
                r = ''; if isempty(x.a.(sn)), r = x.a_reason.(sn); end
            else
                r = '';                                           % does not reach e: a = 0
            end
    end
end
