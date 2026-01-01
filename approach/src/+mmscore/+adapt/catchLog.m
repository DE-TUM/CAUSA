function catchLog(site, ctx, ME)
%MMSCORE.ADAPT.CATCHLOG  Record that an error-handling branch fired.
%
%   mmscore.adapt.catchLog(SITE, CTX)      SITE is 'file:line'
%   mmscore.adapt.catchLog(SITE, CTX, ME)  also records the exception
%
%   CTX is a struct carrying the full context needed to attribute the firing to
%   a reported row. Every field is optional, but a site that CAN supply one and
%   does not makes its firings unattributable -- which is exactly what made the
%   first census report 9 firings it could not assign to any part:
%
%       .subject   'v2' | 'cocome' | 'uncertaintree' | scenario label
%       .domain    scenario/domain name
%       .part      scoped element the reported row is about
%       .source    source being scaled, when the failure is in a re-propagation
%       .k         scale factor
%
%   A char CTX is accepted and recorded as a free-text note.
%
%   This NEVER changes control flow or the value the catch returns. It exists so
%   the blast radius of a swallowed error can be measured before the swallow is
%   removed, and so the fix cannot erase the evidence of what it hid.
%
%   Off unless MMSCORE_CATCH_LOG names a file to append to. The file is CSV with
%   a fixed column order:
%       site,subject,domain,part,source,k,identifier,message

    f = getenv('MMSCORE_CATCH_LOG');
    if isempty(f), return; end

    subject = ''; domain = ''; part = ''; source = ''; kk = ''; note = '';
    if nargin >= 2 && ~isempty(ctx)
        if ischar(ctx) || isstring(ctx)
            note = char(ctx);
        elseif isstruct(ctx)
            subject = getf(ctx, 'subject');
            domain  = getf(ctx, 'domain');
            part    = getf(ctx, 'part');
            source  = getf(ctx, 'source');
            kk      = getf(ctx, 'k');
            note    = getf(ctx, 'note');
        end
    end

    id = ''; msg = '';
    if nargin >= 3 && ~isempty(ME)
        try, id = ME.identifier; msg = ME.message; catch, end
    end
    if ~isempty(note)
        if isempty(msg), msg = note; else, msg = [note ' | ' msg]; end
    end

    try
        fid = fopen(f, 'a');
        if fid > 0
            fprintf(fid, '%s,%s,%s,%s,%s,%s,%s,%s\n', ...
                clean(site), clean(subject), clean(domain), clean(part), ...
                clean(source), clean(kk), clean(id), clean(msg));
            fclose(fid);
        end
    catch
    end
end

function v = getf(s, name)
    v = '';
    if isfield(s, name)
        x = s.(name);
        if isnumeric(x) || islogical(x)
            if isscalar(x), v = sprintf('%.17g', double(x)); end
        elseif ischar(x) || isstring(x)
            v = char(x);
        end
    end
end

function s = clean(s)
    if isempty(s), s = ''; return; end
    s = char(s);
    s = strrep(s, sprintf('\n'), ' ');
    s = strrep(s, sprintf('\r'), ' ');
    s = strrep(s, ',', ';');
end
