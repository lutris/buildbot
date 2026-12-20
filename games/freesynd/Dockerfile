FROM registry.gitlab.steamos.cloud/steamrt/sniper/sdk:latest

RUN mkdir -p /build/artifacts
WORKDIR /build
COPY lib /build/lib
COPY build.sh /build
RUN apt update
RUN apt-get install -y cmake subversion git libsdl2-dev libsdl-image1.2-dev libsdl-mixer1.2-dev libpng-dev
CMD ["/build/build.sh"]
