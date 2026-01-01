classdef BoolRelation < mms.prop.DiscreteRelation
% BOOLRELATION - DEPRECATED thin alias (Gate 10.1): the GF(2)/logical
% special case of mms.prop.DiscreteRelation, kept so no Sec.-9 test or
% caller is edited. Enforces logical storage and the GF(2) field; all
% semantics (satisfies, reverse, coupling) live in the parent. New code
% should construct DiscreteRelation (or use fromMap) directly.
%
%     R_e = { (x_s, x_t) | Hs x_s (+) Ht x_t = h }   over GF(2).
%
% fromLogical(Fb, fb) -> Hs = Fb, Ht = I, h = fb: correct ONLY in
% characteristic 2 where -Fb = Fb (see DiscreteRelation.fromMap for the
% signed general convention).

    methods
        function obj = BoolRelation(Hs, Ht, h, field, aligned)
            % BoolRelation(Hs, Ht, h [, field [, aligned]])   binary form
            % BoolRelation({H_1..H_k}, h)                     n-ary GF(2) form
            %
            % MATLAB forbids conditional superclass-constructor calls
            % (m_super_ctor_not_top), so both call forms are normalized into
            % superArgs FIRST and the parent is called exactly once below.
            narginchk(2, 5);
            if nargin == 2 && iscell(Hs)
                blocks = Hs; hh = Ht;
                for i = 1:numel(blocks)
                    if ~islogical(blocks{i}) || ~ismatrix(blocks{i})
                        error('mms:dimension_mismatch', ...
                            'H{%d} must be a logical matrix.', i);
                    end
                end
                if ~islogical(hh)
                    error('mms:dimension_mismatch', 'h must be logical.');
                end
                superArgs = {blocks, hh, mms.field.GF2()};   % raw n-ary: product semantics
            else
                narginchk(3, 5);
                if nargin < 4, field = mms.field.GF2(); end
                if nargin < 5, aligned = false; end
                superArgs = {};   % filled by the legacy validation below
            end
            if isempty(superArgs)
                if ~isa(field, 'mms.field.Field')
                    error('mms:dimension_mismatch', 'field must be a mms.field.Field.');
                end
                if ~islogical(Hs) || ~ismatrix(Hs)
                    error('mms:dimension_mismatch', 'Hs must be a logical matrix.');
                end
                if ~islogical(Ht) || ~ismatrix(Ht)
                    error('mms:dimension_mismatch', 'Ht must be a logical matrix.');
                end
                if size(Ht, 1) ~= size(Hs, 1)
                    error('mms:dimension_mismatch', ...
                        'Hs and Ht must have the same number of rows.');
                end
                if ~islogical(h) || ~isequal(size(h), [size(Hs, 1) 1])
                    error('mms:dimension_mismatch', ...
                        'h must be %d x 1 logical.', size(Hs, 1));
                end
                superArgs = {Hs, Ht, h, field, logical(aligned)};
            end
            obj = obj@mms.prop.DiscreteRelation(superArgs{:});
        end
    end

    methods (Static)
        function r = fromLogical(Fb, fb)
            % legacy transfer x_t = Fb x_s (+) fb ==> Hs = Fb, Ht = I, h = fb
            if ~islogical(Fb) || ~ismatrix(Fb)
                error('mms:dimension_mismatch', 'Fb must be a logical matrix.');
            end
            nt = size(Fb, 1);
            if ~islogical(fb) || ~isequal(size(fb), [nt 1])
                error('mms:dimension_mismatch', 'fb must be %d x 1 logical.', nt);
            end
            field = mms.field.GF2();
            % lowered functional transfer -> identity-aware ('aligned')
            % semantics, exactly as the retired AffineMap path. Stays a
            % BoolRelation: apply DISPATCHES on the class (boolean-LZ route).
            r = mms.prop.BoolRelation(Fb, field.eye(nt), fb, field, true);
        end
    end
end
