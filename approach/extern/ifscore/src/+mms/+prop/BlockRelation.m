classdef BlockRelation
% BLOCKRELATION - a block-diagonal relation pair on ONE hyperedge (Gate R4,
% N_ARY_DESIGN.md): a continuous affine relation and a GF(2)/field relation
% acting on the uncoupled blocks (B4) of the same endpoints,
%
%     R_e = { (x_1..x_k) | sum_i H_i x_i^c = h  AND  (+)_i B_i x_i^b = hb }.
%
% This is the relational retirement of the deleted AffineMap's
% block-diagonal action (F on the continuous block, Fb on the Boolean
% block, ONE edge in the incidence graph). Either block may be absent
% ([]); at least one must be present; if both are present their arities
% must agree (same endpoints).

    properties (SetAccess = immutable)
        cont    % mms.prop.Relation or []
        disc    % mms.prop.DiscreteRelation or []
    end
    properties (Dependent)
        k       % arity (shared by the present blocks)
    end

    methods
        function obj = BlockRelation(contRel, discRel)
            narginchk(2, 2);
            if ~(isempty(contRel) || isa(contRel, 'mms.prop.Relation'))
                error('mms:dimension_mismatch', ...
                    'cont must be a mms.prop.Relation or [].');
            end
            if ~(isempty(discRel) || isa(discRel, 'mms.prop.DiscreteRelation'))
                error('mms:dimension_mismatch', ...
                    'disc must be a mms.prop.DiscreteRelation or [].');
            end
            if isempty(contRel) && isempty(discRel)
                error('mms:dimension_mismatch', ...
                    'a BlockRelation needs at least one block.');
            end
            if ~isempty(contRel) && ~isempty(discRel) && contRel.k ~= discRel.k
                error('mms:dimension_mismatch', ...
                    'block arities disagree (cont k=%d, disc k=%d).', ...
                    contRel.k, discRel.k);
            end
            obj.cont = contRel; obj.disc = discRel;
        end

        function v = get.k(obj)
            if ~isempty(obj.cont), v = obj.cont.k; else, v = obj.disc.k; end
        end
    end
end
