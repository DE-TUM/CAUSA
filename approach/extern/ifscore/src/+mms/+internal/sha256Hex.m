function h = sha256Hex(str)
% SHA256HEX - SHA-256 of a char vector's UTF-8 bytes, lowercase hex.

md = java.security.MessageDigest.getInstance('SHA-256');
md.update(unicode2native(str, 'UTF-8'));
h = lower(reshape(dec2hex(typecast(md.digest(), 'uint8'))', 1, []));
end
