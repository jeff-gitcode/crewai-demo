param(
    [string]$Image = $env:CREWAI_VALIDATION_DOCKER_IMAGE
)

if (-not $Image) {
    $Image = "crewai-sdlc-validation:local"
}

docker build -f Dockerfile.validation -t $Image .
