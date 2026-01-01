function line = writeManifest(runDir, cfg)
% WRITEMANIFEST - append one manifest line (design rule 7): git describe,
% CORA version, MATLAB version, master seed, canonical config hash,
% ISO-8601 timestamp, outputs. No result without a manifest line. Extra
% cfg fields are surfaced at top level (e.g. generator pins for the gate
% corpus); the config hash covers cfg canonically (field-order-invariant).

if ~isfolder(runDir), mkdir(runDir); end

doc = struct();
root = mms.util.rootPath();
[st, gd] = system(sprintf('git -C "%s" describe --always --dirty', root));
if st == 0, doc.git_describe = strtrim(gd); else, doc.git_describe = 'unknown'; end
try
    doc.cora_version = char(CORAVERSION());
catch
    doc.cora_version = 'unavailable';
end
doc.matlab_version = version();

seed = -1;
if isfield(cfg, 'masterSeed'), seed = cfg.masterSeed;
elseif isfield(cfg, 'seed'),   seed = cfg.seed;
end
doc.seed = seed;
doc.config_hash = mms.internal.sha256Hex(mms.internal.canonicalJson(cfg));
doc.timestamp = char(datetime('now', 'TimeZone', 'UTC', ...
    'Format', 'uuuu-MM-dd''T''HH:mm:ss''Z'''));
if isfield(cfg, 'outputs'), doc.outputs = cfg.outputs; else, doc.outputs = {}; end

% surface remaining cfg fields at top level (no overwrite of standard ones)
fn = fieldnames(cfg);
for i = 1:numel(fn)
    if ~isfield(doc, fn{i}) && ~any(strcmp(fn{i}, {'masterSeed'}))
        doc.(fn{i}) = cfg.(fn{i});
    end
end

line = jsonencode(doc);
fid = fopen(fullfile(runDir, 'manifest.jsonl'), 'a');
cleaner = onCleanup(@() fclose(fid));
fprintf(fid, '%s\n', line);
end
