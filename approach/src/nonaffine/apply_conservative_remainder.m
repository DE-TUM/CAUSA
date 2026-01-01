function [cs_func, notes] = apply_conservative_remainder( ...
        rel, symbols, c_global, widths, tgt_idx, cross_dim, is_nominal, notes, id_pairs)
%APPLY_CONSERVATIVE_REMAINDER  Make a linearized relation SOUND when possible.
%
%   NON-AFFINE MODULE. Part of the optional nonaffine/ extension — the CORE
%   affine approach never calls this. It is invoked only from the dispatch's
%   parametric / structural (cross-dimension) branches, which handle relations
%   the affine closure assumption does not cover. See nonaffine/README.md.
%
%   Computes the linearization remainder bound and, when finite and positive,
%   wraps the parametric adapter so the mapped set F*Z+f is Minkowski-inflated
%   by one generator of half-width r in the target dimension:
%
%       Z_new = (F * Z_source + f)  ⊕  r * e_tgt
%
%   This is conservative linearization: the enclosure is guaranteed to
%   contain the true nonlinear image over the elements' native ranges
%   (soundness), at the cost of tightness.
%
%   The remainder is computed by CORA's Taylor models (see taylm_remainder) —
%   the established conservative-linearization method — so it is sound for any
%   differentiable g, including transcendental relations.
%
%   notes.soundness:
%     'exact_affine'                — remainder is exactly 0 (linear map)
%     'conservative_linearization'  — remainder bound r > 0 applied
%     'not_guaranteed'              — no sound bound available (nominal
%                                     coefficient / undeclared constant, or
%                                     unparseable expression)

    cs_func = @parametric_cs_adapted;
    notes.remainder = NaN;
    notes.soundness = 'not_guaranteed';

    if is_nominal
        % Coefficient itself rests on unmodeled parameters — the remainder
        % of a wrong linearization is meaningless. No soundness claim.
        od2b_census('placeholder:nominal_remainder_skipped', '%s: %s', getid(rel), rel.expression);   % OD2b B6
        return;
    end

    if nargin < 9, id_pairs = {}; end   % v21 label post-pass: element ids -> symbols
    [r, rinfo] = taylm_remainder(rel, symbols, c_global, widths, id_pairs);
    notes.remainder = r;
    notes.remainder_info = rinfo;

    if isnan(r)
        od2b_census('placeholder:no_remainder', '%s: %s (%s)', getid(rel), rel.expression, rinfo.reason);   % OD2b B6
        return;
    end
    if r == 0
        notes.soundness = 'exact_affine';
        return;
    end

    notes.soundness = 'conservative_linearization';
    notes.detail = sprintf('%s +remainder=%.4g', notes.detail, r);
    if cross_dim
        cs_func = @(Zs, Zt, Fp, fp) ...
            inflate_dim(parametric_cs_adapted(Zs, Zt, Fp, fp), tgt_idx, r);
    end
end

function s = getid(rel)
    s = ''; if isfield(rel, 'id'), s = rel.id; end
end
