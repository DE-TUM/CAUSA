function s = rewriteMinMax(s)
%REWRITEMINMAX  min(a, b) -> ((a)+(b)-abs((a)-(b)))/2 and max(a, b) ->
%   ((a)+(b)+abs((a)-(b)))/2 in expression text, innermost first; more than two
%   arguments fold left. An exact identity, used so that the symbolic toolbox
%   (classifyExpression, intervalRemainder) never sees min/max.
    while true
        [st, en, tok] = regexp(s, '(?<![A-Za-z0-9_])(min|max)\s*\(', 'start', 'end', 'tokens');
        if isempty(st), return; end
        % innermost call: the last opening whose argument list holds no further min/max
        k = numel(st);
        p0 = en(k);                                   % index of '('
        depth = 0; cuts = p0; q = p0;
        while true
            q = q + 1;
            if q > numel(s), error('mmscore:state:minmaxParse', 'unbalanced parentheses: %s', s); end
            c = s(q);
            if c == '(', depth = depth + 1;
            elseif c == ')'
                if depth == 0, break; end
                depth = depth - 1;
            elseif c == ',' && depth == 0
                cuts(end+1) = q; %#ok<AGROW>
            end
        end
        cuts(end+1) = q; %#ok<AGROW>
        args = arrayfun(@(j) strtrim(s(cuts(j)+1:cuts(j+1)-1)), 1:numel(cuts)-1, 'UniformOutput', false);
        if numel(args) < 2, error('mmscore:state:minmaxParse', '%s with one argument: %s', tok{k}{1}, s); end
        sg = '-'; if strcmp(tok{k}{1}, 'max'), sg = '+'; end
        v = args{1};
        for j = 2:numel(args)
            v = sprintf('((%s)+(%s)%sabs((%s)-(%s)))/2', v, args{j}, sg, v, args{j});
        end
        s = [s(1:st(k)-1) '(' v ')' s(q+1:end)];
    end
end
