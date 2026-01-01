function run_p3(configFile)
%RUN_P3  Run the revision harness (p3_batch: single-source arm, joint arm, ordered revision) from a config.
%   CONFIGFILE (JSON, relative to the CAUSA root or absolute):
%     tasks          task file (paths inside are mapped to subjects/ by causa_subject)
%     tag            output prefix (<tag>_info.jsonl, _plan.json, _runs.jsonl)
%     out            output folder, relative to the CAUSA root (a results/<rq>/rerun/... folder)
%     remainderMode  'fixed' | 'scaled' | 'shaped', always set explicitly (docs/PROVENANCE.md names the mode
%                    of every paper number); p3_batch's own default is not used
%   Start MATLAB in the CAUSA root (startup.m).
    R = causa_root();
    if ~isfile(configFile), configFile = fullfile(R, configFile); end
    C = jsondecode(fileread(configFile));
    assert(isfield(C, 'remainderMode') && ~isempty(C.remainderMode), 'run_p3:mode', 'config must set remainderMode');
    tasks = C.tasks; if ~isfile(tasks), tasks = fullfile(R, tasks); end
    out = fullfile(R, C.out);
    if ~exist(out, 'dir'), mkdir(out); end
    p3_batch(tasks, out, C.tag, C.remainderMode);
end
