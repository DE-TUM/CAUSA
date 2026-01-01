function out = idCounter(op, k)
% IDCOUNTER - the single persistent session-global generator-identity counter
% (design rule 3). Internal; use mms.id.mint / peek / reset.

persistent counter
if isempty(counter)
    counter = int64(0);
end

switch op
    case 'mint'
        out = counter + int64(1:k);   % 1xk int64, strictly increasing
        counter = counter + int64(k);
    case 'peek'
        out = counter;
    case 'reset'
        counter = int64(0);
        out = counter;
    otherwise
        error('mms:internal', 'Unknown idCounter op "%s".', op);
end
end
