FROM ubuntu:22.04

# Android build + headless-emulator dev environment for the Crash Factory
# pipeline. Adapted from the CVE-Factory dev-env Dockerfile (same base image,
# proxy/locale conventions), replacing the Docker-in-Docker toolchain with
# the Android SDK cmdline-tools, platform-tools (adb), a system-image for a
# headless AVD, and Gradle/JDK for the Builder agent's dual-version builds.
#
# KVM note: hardware-accelerated emulation requires /dev/kvm passed through
# from the host (docker run --device /dev/kvm, or the equivalent in
# docker-compose.yaml). Without it the emulator falls back to slow software
# rendering (-gpu swiftshader_indirect, already set in local_emulator_client.py)
# but will still boot - just much slower. This is a per-host runtime concern,
# not something fixable in the image itself.

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=UTC
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

ARG http_proxy
ARG https_proxy
ENV http_proxy=$http_proxy \
    https_proxy=$https_proxy

RUN apt-get update && apt-get upgrade -y && \
    apt-get install -y \
    build-essential \
    curl \
    wget \
    git \
    vim \
    htop \
    net-tools \
    iputils-ping \
    software-properties-common \
    apt-transport-https \
    ca-certificates \
    gnupg \
    lsb-release \
    sudo \
    locales \
    tzdata \
    python3 \
    python3-pip \
    python3-venv \
    tree \
    jq \
    unzip \
    zip \
    openjdk-17-jdk \
    libgl1 \
    libpulse0 \
    libxcomposite1 \
    libxcursor1 \
    libxi6 \
    libxdamage1 \
    libxrandr2 \
    libxtst6 \
    qemu-kvm \
    cpu-checker && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

RUN locale-gen en_US.UTF-8 && \
    update-locale LANG=en_US.UTF-8

ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64

# --- Android SDK cmdline-tools, platform-tools, emulator, build-tools ---
ENV ANDROID_SDK_ROOT=/opt/android-sdk
ENV ANDROID_HOME=$ANDROID_SDK_ROOT
ENV PATH=$PATH:$ANDROID_SDK_ROOT/cmdline-tools/latest/bin:$ANDROID_SDK_ROOT/platform-tools:$ANDROID_SDK_ROOT/emulator

ARG CMDLINE_TOOLS_VERSION=11076708
RUN mkdir -p $ANDROID_SDK_ROOT/cmdline-tools && \
    curl -sSL -o /tmp/cmdline-tools.zip \
      "https://dl.google.com/android/repository/commandlinetools-linux-${CMDLINE_TOOLS_VERSION}_latest.zip" && \
    unzip -q /tmp/cmdline-tools.zip -d $ANDROID_SDK_ROOT/cmdline-tools && \
    mv $ANDROID_SDK_ROOT/cmdline-tools/cmdline-tools $ANDROID_SDK_ROOT/cmdline-tools/latest && \
    rm /tmp/cmdline-tools.zip

# Accept licenses non-interactively, then install the pieces the pipeline needs:
# platform-tools (adb), emulator, a build-tools/platform matching config.yaml's
# emulator.api_level default (33), and a google_apis x86_64 system image for
# headless AVD creation (local_emulator_client.py's ensure_avd()).
RUN yes | sdkmanager --licenses > /dev/null && \
    sdkmanager --install \
      "platform-tools" \
      "emulator" \
      "platforms;android-33" \
      "build-tools;33.0.2" \
      "system-images;android-33;google_apis;x86_64" \
      > /dev/null

# --- Gradle (Builder agent's dual-version APK assembly) ---
# Projects typically vendor their own gradlew wrapper; a system Gradle is kept
# as a fallback for repos that don't ship one (script_executor.py's
# build_variant() prefers ./gradlew when present, falling back to `gradle`).
ARG GRADLE_VERSION=8.7
RUN curl -sSL -o /tmp/gradle.zip \
      "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" && \
    unzip -q /tmp/gradle.zip -d /opt && \
    ln -s /opt/gradle-${GRADLE_VERSION}/bin/gradle /usr/local/bin/gradle && \
    rm /tmp/gradle.zip

# gh CLI, used by mining/wide_issue_search.py and the Miner agent
RUN curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
      -o /usr/share/keyrings/githubcli-archive-keyring.gpg && \
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
      | tee /etc/apt/sources.list.d/github-cli.list > /dev/null && \
    apt-get update && apt-get install -y gh && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

CMD ["/bin/bash"]
