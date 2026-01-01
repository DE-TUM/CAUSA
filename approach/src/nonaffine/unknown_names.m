function names = unknown_names(ME)
%UNKNOWN_NAMES  The name list carried by a mmscore:expr:unknownName error.
%
%   names = unknown_names(ME)
%
%   prepare_expr_eval raises mmscore:expr:unknownName with the message
%       unknown name(s) [n1,n2,...] in expression: <expr>
%   This returns {'n1','n2',...}. Any other error is rethrown unchanged, so a
%   caller can write
%       catch ME, names = unknown_names(ME); ... end
%   and convert only this one error into an explicit "undefined" status.
    if ~strcmp(ME.identifier, 'mmscore:expr:unknownName')
        rethrow(ME);
    end
    tok = regexp(ME.message, '^unknown name\(s\) \[([^\]]*)\]', 'tokens', 'once');
    assert(~isempty(tok), 'mmscore:expr:unknownNameFormat', ...
           'mmscore:expr:unknownName message not in the documented form: %s', ME.message);
    names = strsplit(tok{1}, ',');
end
