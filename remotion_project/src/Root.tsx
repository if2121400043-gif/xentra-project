import React from 'react';
import { Composition } from 'remotion';
import { MainVideo } from './MainVideo';
import scriptData from './scriptData.json';

export const RemotionRoot: React.FC = () => {
  const totalFrames =
    typeof scriptData?.total_frames === 'number'
      ? scriptData.total_frames
      : 6600;

  return (
    <>
      <Composition
        id="MainVideo"
        component={MainVideo}
        durationInFrames={totalFrames}
        fps={60}
        width={1080}
        height={1920}
      />
    </>
  );
};