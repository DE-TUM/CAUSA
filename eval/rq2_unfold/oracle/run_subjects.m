function run_subjects(outDir)
%RUN_SUBJECTS  Phase 2, V2/V3: mmscore.state on the 27 subjects (11 v2,
%   CoCoME, 15 UncertainTree) and the 15 MSL manifest files.
    here = fileparts(mfilename('fullpath'));
    if nargin < 1, outDir = fullfile(causa_root(), 'results', 'rq2_unfold', 'rerun', 'oracle'); end
    if ~isfolder(outDir), mkdir(outDir); end
    R = causa_root();
    paths = {}; ids = {}; labels = {};
    doms = mmscore.io.corpus();
    for i = 1:numel(doms)
        d = doms(i); jp = fullfile(R, 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', d.json_file);
        if exist(jp, 'file') == 2
            paths{end+1} = jp; ids{end+1} = d.scenario_id; labels{end+1} = ['v2/' d.name]; %#ok<AGROW>
        end
    end
    paths{end+1} = fullfile(R, 'subjects', 'cocome', 'cocome_mms.json');
    ids{end+1} = 'cocome_qos_01_trading_system_sale'; labels{end+1} = 'cocome';
    ud = fullfile(R, 'subjects', 'uncertaintree'); dl = dir(fullfile(ud, 'utree_*_mms.json'));
    for i = 1:numel(dl)
        jp = fullfile(ud, dl(i).name); raw = jsondecode(fileread(jp)); if iscell(raw), raw = raw{1}; end
        paths{end+1} = jp; ids{end+1} = raw(1).scenario_id; labels{end+1} = ['utree/' dl(i).name]; %#ok<AGROW>
    end
    run_list(outDir, 'subjects', paths, ids, labels);
    T = readtable(fullfile(R, 'subjects', 'msl', 'protocol', 'MANIFEST_v021.csv'), 'TextType', 'string', 'Delimiter', ',');
    mp = {}; mi = {}; ml = {};
    for i = 1:height(T)
        jp = causa_subject(['msl/' char(T.file(i))]); raw = jsondecode(fileread(jp)); if iscell(raw), raw = raw{1}; end
        mp{end+1} = jp; mi{end+1} = raw(1).scenario_id; ml{end+1} = ['msl/' char(T.system(i))]; %#ok<AGROW>
    end
    run_list(outDir, 'msl', mp, mi, ml);
end
