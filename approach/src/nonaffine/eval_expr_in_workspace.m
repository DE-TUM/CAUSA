function val = eval_expr_in_workspace(rhs, ws)
%EVAL_EXPR_IN_WORKSPACE  Evaluate a string expression with variables from ws.
%   Handles both bare RHS ("x + y") and multi-equation scripts
%   ("MAP = x/3; result_ = MAP / z").
%
%   Standalone (shared by run_mms_scenario and relation_affine_certificate).
    names = fieldnames(ws);
    for i = 1:numel(names)
        eval([names{i} ' = ' sprintf('%.15g', ws.(names{i})) ';']);
    end
    if contains(rhs, 'result_')
        % Multi-equation script: execute and read result_
        eval([rhs ';']);
        val = result_;
    else
        val = eval(rhs);
    end
end
