<?php
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

$allowedOrigin = getenv('ROLLBOT_ALLOWED_ORIGIN') ?: 'https://chatroll.com.mx';
$origin = $_SERVER['HTTP_ORIGIN'] ?? '';
if ($origin !== '') {
    header('Vary: Origin');
    if ($origin === $allowedOrigin) {
        header('Access-Control-Allow-Origin: ' . $allowedOrigin);
    }
}
header('Access-Control-Allow-Headers: Content-Type');
header('Access-Control-Allow-Methods: POST, OPTIONS');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(204);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(405);
    echo json_encode(['ok' => false, 'error' => 'method_not_allowed']);
    exit;
}

$target = getenv('AGENT_API_URL');
$localConfig = __DIR__ . '/config.local.php';
if (!$target && is_readable($localConfig)) {
    $config = require $localConfig;
    if (is_array($config) && isset($config['AGENT_API_URL'])) {
        $target = (string) $config['AGENT_API_URL'];
    }
}
if (!$target) {
    http_response_code(503);
    echo json_encode([
        'ok' => false,
        'error' => 'agent_api_not_configured',
        'message' => 'Configure AGENT_API_URL in the Hostinger PHP environment.'
    ]);
    exit;
}

$raw = file_get_contents('php://input');
if (!is_string($raw) || $raw === '') {
    http_response_code(400);
    echo json_encode(['ok' => false, 'error' => 'invalid_request']);
    exit;
}

$input = json_decode($raw, true);
if (!is_array($input)) {
    http_response_code(400);
    echo json_encode(['ok' => false, 'error' => 'invalid_json']);
    exit;
}

$question = isset($input['question']) ? trim((string) $input['question']) : '';
if ($question === '' || strlen($question) > 5000) {
    http_response_code(400);
    echo json_encode(['ok' => false, 'error' => 'invalid_question']);
    exit;
}

$sessionId = $input['session_id'] ?? null;
if (!is_string($sessionId) || !preg_match('/\A[a-f0-9]{32}\z/', $sessionId)) {
    http_response_code(400);
    echo json_encode(['ok' => false, 'error' => 'invalid_session']);
    exit;
}

$target = rtrim(trim($target), '/');
if (!preg_match('#^https://[^/]+\.execute-api\.[a-z0-9-]+\.amazonaws\.com/.+#i', $target)
    && !preg_match('#^https://[^/]+\.amazonaws\.com/.+#i', $target)) {
    http_response_code(503);
    echo json_encode([
        'ok' => false,
        'error' => 'invalid_agent_api_url',
        'message' => 'AGENT_API_URL must be an HTTPS AWS API Gateway WebApiUrl.'
    ]);
    exit;
}
$path = parse_url($target, PHP_URL_PATH);
if (!$path || rtrim($path, '/') === '') {
    $target .= '/ask';
} elseif (substr(rtrim($path, '/'), -4) !== '/ask') {
    $target .= '/ask';
}

$payload = json_encode([
    'question' => $question,
    'session_id' => $sessionId
], JSON_UNESCAPED_UNICODE);

$headers = ['Content-Type: application/json'];
$apiKey = getenv('AGENT_API_KEY');
if ($apiKey) {
    $headers[] = 'X-Api-Key: ' . $apiKey;
}

$ch = curl_init($target);
curl_setopt_array($ch, [
    CURLOPT_POST => true,
    CURLOPT_POSTFIELDS => $payload,
    CURLOPT_HTTPHEADER => $headers,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_CONNECTTIMEOUT => 10,
    CURLOPT_TIMEOUT => 60,
]);
$body = curl_exec($ch);
$status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
$curlError = curl_error($ch);
curl_close($ch);

if ($body === false || $curlError !== '') {
    http_response_code(502);
    echo json_encode(['ok' => false, 'error' => 'agent_unavailable']);
    exit;
}

http_response_code($status >= 200 && $status < 600 ? $status : 502);
echo $body;
